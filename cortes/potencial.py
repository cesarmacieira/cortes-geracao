"""Quanto a usina geraria sem corte no dia D, estimado com a previsão do tempo emitida na véspera.

O modelo é refeito por mês e prevê só o mês seguinte: nenhuma linha recebe estimativa de um modelo que já a viu.
"""
from __future__ import annotations

from datetime import date, timedelta

import joblib
import numpy as np
import polars as pl
from sklearn.ensemble import HistGradientBoostingRegressor

import config as C
from cortes import tempo
from cortes.base import ATRASO

E = pl.col
CH = ["codigo", "dia", "hora"]
CLIMA = [f"{c}_{m}" for c in ("vento", "sol") for m in tempo.MODELOS]
VIZINHAS = [f"vento_{m}_{n}" for m in tempo.MODELOS for n in ("antes", "depois")]
X = ["cod", "hora", "mes", "cap", "prev_fc", "prev_fc_antes", "prev_fc_depois", "vies_previsao", "pot_m7", "pot_m28", *CLIMA, *VIZINHAS]
SISTEMA = ["pot_sin", "pot_dif_sin", "pot_ne", "folga_tempo", "folga_tempo_min", "pot_dif_dia", "sol_br", "vento_br",
           "pot_estado", "pot_dif_ponto"]
NOVAS = ["pot_prev", "pot_dif", "pot_prev_dia", "pot_folga_ons", "parecidos_pot", "razao_pot", *CLIMA, *SISTEMA]
PASTA = C.PROCESSADOS / "potencial"


def clima(base: pl.DataFrame, locais: pl.DataFrame) -> pl.DataFrame:
    dias = base["dia"].unique().sort().to_list()
    loc = base.select("codigo").unique().join(locais, on="codigo").drop_nulls().sort("codigo")
    lat, lon, n = loc["lat"].to_numpy(), loc["lon"].to_numpy(), loc.height
    cols = {}
    for m in tempo.MODELOS:
        cols[f"vento_{m}"], cols[f"sol_{m}"] = (a.ravel() for a in tempo.ler_pontos(m, dias, lat, lon))
    t = pl.DataFrame({"dia": np.repeat(np.array(dias, "datetime64[D]"), 24 * n), "hora": np.tile(np.repeat(np.arange(24, dtype="int8"), n), len(dias)),
                      "codigo": np.tile(loc["codigo"].to_numpy(), 24 * len(dias)), **cols})
    return t.with_columns(E("codigo").cast(base.schema["codigo"]), *(E(c).fill_nan(None) for c in CLIMA))


def _matriz(d: pl.DataFrame, cods: list) -> np.ndarray:
    ordem = {c: i for i, c in enumerate(cods)}
    x = d.with_columns(cod=E("codigo").replace_strict(ordem, default=None, return_dtype=pl.Float32),
                       mes=E("dia").dt.month()).select([E(c).cast(pl.Float32) for c in X]).to_numpy(writable=True)
    x[:, np.isnan(x).all(0)] = 0        # previsão que ainda não existia no período: coluna sem efeito
    return x


def _modelo(treino: pl.DataFrame, fonte: str) -> tuple:
    cods = treino["codigo"].unique().sort().to_list()
    x = _matriz(treino, cods)
    m = HistGradientBoostingRegressor(loss="squared_error", learning_rate=0.08, max_iter=250, max_leaf_nodes=63, min_samples_leaf=100,
                                      max_features=0.5, l2_regularization=1.0, early_stopping=False, random_state=42,
                                      categorical_features=[0] if len(cods) <= 255 else None)
    return m.fit(x, treino["pot_fc"].to_numpy()), cods


def estimar(b: pl.DataFrame) -> pl.DataFrame:
    """Coluna pot_prev, mês a mês e por fonte. Os modelos ficam guardados: no dia a dia só o mês novo é treinado."""
    PASTA.mkdir(parents=True, exist_ok=True)
    partes = []
    for mes in b["dia"].dt.truncate("1mo").unique().sort().to_list():
        for fonte in ("eolica", "solar"):
            horas = E("hora").is_between(4, 19) if fonte == "solar" else pl.lit(True)
            f = b.filter((E("fonte") == fonte) & horas)
            alvo = f.filter(E("dia").dt.truncate("1mo") == mes)
            treino = f.filter((E("dia") <= mes - timedelta(days=ATRASO + 1)) & E("pot_fc").is_not_null())
            if treino["dia"].n_unique() < 45 or not alvo.height:
                continue
            arq = PASTA / f"{fonte}_{mes:%Y_%m}.joblib"
            if arq.exists():
                m, cods = joblib.load(arq)
            else:
                m, cods = _modelo(treino, fonte)
                joblib.dump((m, cods), arq, compress=3)
            partes.append(alvo.select(CH).with_columns(pot_prev=pl.Series(np.clip(m.predict(_matriz(alvo, cods)), 0, 1.1).astype("float32"))))
            print("potencial", mes, fonte, treino.height, flush=True)
    b = b.join(pl.concat(partes), on=CH, how="left")
    tem = E("dia") >= pl.concat(partes)["dia"].min()
    return b.with_columns(pot_prev=pl.when((E("fonte") == "solar") & ~E("hora").is_between(4, 19) & tem).then(0.0).otherwise(E("pot_prev")).cast(pl.Float32))


def adicionar(b: pl.DataFrame, locais: pl.DataFrame) -> pl.DataFrame:
    b = b.with_columns(pot_fc=((E("geracao") + E("perda")) / E("cap")).clip(0, 1.2))
    b = b.join(clima(b, locais), on=CH, how="left")
    m = b.filter(E("pot_fc").is_not_null()).select(*CH, "pot_fc").sort("codigo", "hora", "dia")
    for n in (7, 28):
        r = m.rolling("dia", period=f"{n}d", group_by=["codigo", "hora"]).agg(E("pot_fc").mean().alias(f"pot_m{n}"))
        b = b.join(r.with_columns(E("dia") + timedelta(days=ATRASO)), on=CH, how="left")
    b = b.sort(CH).with_columns(E(c).shift(s).over("codigo", "dia").alias(f"{c}_{n}") for c in [f"vento_{m}" for m in tempo.MODELOS]
                                for s, n in ((1, "antes"), (-1, "depois")))
    b = estimar(b)
    # Do potencial da usina para o sistema: o que o tempo indica contra o que o ONS programou
    b = b.with_columns(pot_mw=E("pot_prev") * E("cap"), pot_dif=E("pot_prev") - E("prev_fc")).with_columns(
        dif_mw=pl.when(E("previsto").is_not_null()).then(E("pot_mw") - E("previsto")))
    dh = ["dia", "hora"]
    b = b.with_columns(
        pot_sin=E("pot_mw").sum().over(dh), pot_dif_sin=E("dif_mw").sum().over(dh),
        pot_ne=E("pot_mw").filter(E("id_subsistema") == "NE").sum().over(dh),
        sol_br=E("sol_ifs12").filter(E("fonte") == "solar").mean().over(dh), vento_br=E("vento_ifs12").filter(E("fonte") == "eolica").mean().over(dh),
        pot_estado=E("pot_mw").sum().over("id_estado", *dh) / E("cap").sum().over("id_estado", *dh),
        pot_dif_ponto=E("dif_mw").sum().over("ponto", *dh) / E("cap").sum().over("ponto", *dh))
    sem = E("pot_prev").is_null().all().over("dia")
    b = b.with_columns(pl.when(sem).then(None).otherwise(E(c)).alias(c) for c in ("pot_sin", "pot_dif_sin", "pot_ne", "pot_estado", "pot_dif_ponto"))
    b = b.with_columns(folga_tempo=E("liquida") - E("pot_sin")).with_columns(
        folga_tempo_min=E("folga_tempo").min().over("dia"), pot_dif_dia=E("pot_dif_sin").mean().over("dia"),
        pot_prev_dia=E("pot_prev").mean().over("codigo", "dia"), pot_folga_ons=E("pot_prev") - E("prog_fc"),
        parecidos_pot=E("parecidos") * E("pot_prev"), razao_pot=E("razao_m7") * E("pot_prev"))
    return b.drop("pot_mw", "dif_mw", *VIZINHAS).sort("dia", "hora", "codigo")
