"""Entradas da segunda versão: sensibilidade da usina, dias parecidos, ponto de conexão e programação em volta da hora.

Mesma regra da base: medições só até D-2; a programação do dia D sai na véspera.
"""
from __future__ import annotations

from datetime import timedelta

import numpy as np
import polars as pl

E = pl.col
JANELA_PARECIDOS = 42


def dias_parecidos(h: pl.DataFrame, ultimo, atraso: int) -> pl.DataFrame:
    """Fração cortada da usina, na mesma hora, nos dias recentes em que o sistema tinha folga parecida."""
    dias = pl.DataFrame({"dia": pl.date_range(h["dia"].min(), h["dia"].max(), eager=True)}).with_row_index("i")
    cods = h.select("codigo").unique().sort("codigo").with_row_index("j")
    x = h.select("codigo", "dia", "hora", "geracao", "perda", "folga").join(dias, on="dia").join(cods, on="codigo")
    i, j, k = x["i"].to_numpy(), x["j"].to_numpy(), x["hora"].to_numpy()
    n = dias.height
    folga = np.full((n, 24), np.nan, "float32")
    folga[i, k] = x["folga"].to_numpy()
    perda, pot = (np.zeros((n, 24, cods.height), "float32") for _ in range(2))
    medido = (x["dia"] <= ultimo).to_numpy() & x["perda"].is_not_null().to_numpy()
    p, g = x["perda"].fill_null(0).to_numpy(), x["geracao"].fill_null(0).to_numpy()
    perda[i[medido], k[medido], j[medido]] = p[medido]
    pot[i[medido], k[medido], j[medido]] = (p + g)[medido]
    escala = np.maximum(np.nanstd(folga[:180], axis=0) * 0.4, 1)      # fixada nos primeiros meses, sem olhar adiante
    num, den = np.zeros_like(perda), np.zeros_like(pot)
    for a in range(atraso, atraso + JANELA_PARECIDOS):
        w = np.nan_to_num(np.exp(-0.5 * ((folga[a:] - folga[:-a]) / escala) ** 2) * 0.98 ** a)[:, :, None]
        num[a:] += w * perda[:-a]
        den[a:] += w * pot[:-a]
    v = np.where(den[i, k, j] > 0.5, num[i, k, j] / np.maximum(den[i, k, j], 1e-6), np.nan)
    return x.select("codigo", "dia", "hora").with_columns(parecidos=pl.Series(v.astype("float32"))).with_columns(E("parecidos").fill_nan(None))


def adicionar(h: pl.DataFrame, ponto: pl.DataFrame, atraso: int = 2) -> pl.DataFrame:
    ultimo = h.filter(E("fc").is_not_null())["dia"].max()
    adia = (E("dia") + timedelta(days=atraso)).alias("dia")
    ch = ["codigo", "dia", "hora"]
    h = h.join(ponto, on="codigo", how="left")
    m = h.filter(E("fc").is_not_null()).with_columns(pot=E("geracao") + E("perda"), eletrica=E("perda") * (E("ene") < 0.5))

    # Sensibilidade: parte do que poderia gerar e foi cortada, na mesma hora
    for n in (7, 28):
        r = m.sort("codigo", "hora", "dia").rolling("dia", period=f"{n}d", group_by=["codigo", "hora"]).agg(
            (E("perda").sum() / E("pot").sum().clip(1)).alias(f"razao_m{n}"),
            (E("eletrica").sum() / E("cap").sum()).alias(f"eletrica_m{n}"))
        h = h.join(r.with_columns(adia), on=ch, how="left")
    # Usina no dia todo, e contra a média da região e fonte
    d = m.group_by("codigo", "id_subsistema", "fonte", "dia").agg(E("perda", "pot", "previsto").sum()).with_columns(
        pp=E("pot") * (E("previsto") > 0)).sort("codigo", "dia")
    reg = d.group_by("id_subsistema", "fonte", "dia").agg(rp=E("perda").sum(), rt=E("pot").sum())
    d = d.join(reg, on=["id_subsistema", "fonte", "dia"]).sort("codigo", "dia")
    r3 = d.rolling("dia", period="3d", group_by="codigo").agg(razao_dia_m3=E("perda").sum() / E("pot").sum().clip(1))
    r28 = d.rolling("dia", period="28d", group_by="codigo").agg(
        exposicao=(E("perda").sum() / E("pot").sum().clip(1)) / (E("rp").sum() / E("rt").sum().clip(1)).clip(0.005))
    r7 = d.rolling("dia", period="7d", group_by="codigo").agg(vies_previsao=(E("pp").sum() / E("previsto").sum().clip(1)).clip(0, 3))
    for r in (r3, r28, r7):
        h = h.join(r.with_columns(adia), on=["codigo", "dia"], how="left")
    # Ponto de conexão: vizinhos elétricos
    g = m.group_by("ponto", "dia", "hora").agg(E("perda").sum(), E("cap").sum()).sort("ponto", "hora", "dia")
    h = h.join(g.select("ponto", adia, "hora", perda_ponto_d2=E("perda") / E("cap")), on=["ponto", "dia", "hora"], how="left")
    r = g.rolling("dia", period="7d", group_by=["ponto", "hora"]).agg(perda_ponto_m7=E("perda").sum() / E("cap").sum())
    h = h.join(r.with_columns(adia), on=["ponto", "dia", "hora"], how="left")
    # Quanto do corte programado virou corte, na região
    c = m.group_by("id_subsistema", "dia").agg(E("perda").sum(), E("corte_plan").sum()).sort("id_subsistema", "dia")
    r = c.rolling("dia", period="7d", group_by="id_subsistema").agg(
        conversao=((E("perda").sum() + 1000) / (E("corte_plan").sum() + 1000)).clip(0, 20))
    h = h.join(r.with_columns(adia), on=["id_subsistema", "dia"], how="left")
    h = h.join(dias_parecidos(h, ultimo, atraso), on=ch, how="left").with_columns(
        parecidos_mw_fc=E("parecidos") * E("prev_fc"), razao_prev_fc=E("razao_m7") * E("prev_fc"))

    # Dia D: programação em volta da hora, no dia e no ponto
    h = h.sort("codigo", "dia", "hora").with_columns(
        *(E(c).shift(s).over("codigo", "dia").alias(f"{c}_{n}") for c in ("prev_fc", "corte_plan_fc") for s, n in ((1, "antes"), (-1, "depois"))),
        prev_dia=E("prev_fc").mean().over("codigo", "dia"), corte_plan_usina_dia=E("corte_plan_fc").mean().over("codigo", "dia"),
        corte_plan_ponto=E("corte_plan").sum().over("ponto", "dia", "hora") / E("cap").sum().over("ponto", "dia", "hora"))
    return h.sort("dia", "hora", "codigo")


HISTORICO = ["razao_m7", "razao_m28", "eletrica_m7", "eletrica_m28", "razao_dia_m3", "exposicao", "vies_previsao",
             "perda_ponto_d2", "perda_ponto_m7", "conversao", "parecidos", "parecidos_mw_fc", "razao_prev_fc"]
FORMA = ["prev_fc_antes", "prev_fc_depois", "corte_plan_fc_antes", "corte_plan_fc_depois", "prev_dia", "corte_plan_usina_dia", "corte_plan_ponto"]
