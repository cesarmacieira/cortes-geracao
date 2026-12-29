import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from cortes.base import atributos, casar_codigos
from cortes.bateria import investimento_maximo, simular
from cortes.extras import adicionar
from cortes import potencial, tempo
from cortes.modelo import SEM_TEMPO as ENTRADAS, medir_energia, melhor_limiar


def sim(perda, geracao, limite=100, bloqueada=None, p=10, h=2, ef=0.8):
    return simular(perda, geracao, limite, np.zeros(len(perda), bool) if bloqueada is None else bloqueada, p, h, ef)


def test_bateria_carrega_no_corte_e_entrega_depois():
    r = sim([10, 0, 0], [50, 50, 50])
    assert r["carga"][:, 0].tolist() == [10, 0, 0]
    assert r["entrega"][:, 0].tolist() == [0, 8, 0]          # 10 MWh com 80% de eficiência
    assert r["recuperacao"][0] == pytest.approx(0.8)


def test_bateria_respeita_potencia_energia_conexao_e_bloqueio():
    r = sim([100, 100, 100, 100, 0, 0, 0], [0, 0, 0, 0, 95, 0, 0], bloqueada=np.array([1, 1, 1, 1, 0, 1, 0], bool))
    assert r["carga"].max() <= 10 and r["nivel"].max() <= 20 + 1e-9
    assert r["entrega"][:, 0].tolist() == [0, 0, 0, 0, 5, 0, 10]


def test_bateria_conserva_energia_em_serie_aleatoria():
    g = np.random.default_rng(0)
    perda = np.where(g.random(2000) < 0.3, g.random(2000) * 60, 0)
    r = sim(perda, g.random(2000) * 100, p=[5, 20, 50], h=[1, 4, 8], ef=0.85)
    assert np.allclose(r["carga"].sum(0) * 0.85, r["entrega"].sum(0) + r["nivel"][-1])
    assert (np.diff(r["recuperacao"]) > 0).all() and (r["recuperacao"] <= 0.85).all()


def test_investimento_maximo():
    assert investimento_maximo(1000, 200, 10, 10) == pytest.approx(200)     # R$ 2 mi em 10 MWh
    assert investimento_maximo(1000, 200, 10, 10, 0.1) < 200


def test_metricas():
    assert medir_energia([1, 1], ["a", "a"], np.array([10.0, 0]), np.array([0, 10.0]))["wape_usina_dia"] == 0
    y = np.array([0, 0, 1, 1], bool)
    assert 0.3 < melhor_limiar(y, np.array([0.1, 0.3, 0.6, 0.9])) <= 0.6


def exemplo(ultimo_valor: float):
    """40 dias, duas usinas. Só o último dia medido muda de valor."""
    ini, n = datetime(2026, 1, 1), 40
    linhas, prog, prev, sist = [], [], [], []
    for d in range(n + 2):
        for p in range(48):
            t = ini + timedelta(days=d, minutes=30 * p)
            for i, c in enumerate(("AA", "BB")):
                g = 50.0 + i * 7 + p % 5 + d
                prog.append((c, t.date(), p, g))
                prev.append((f"P{c}", t.date(), p, g + 5, g))
                sist.append((t.date(), p, "NE", "eolica", g))
                if d < n:
                    perda = ultimo_valor if d == n - 1 else 3.0
                    linhas.append((c, f"CJU_{c}", c, "eolica", "BA", "NE", "X", t, t.date(), t.hour, g, 100.0, g, "ENE", perda, perda))
    cortes = pl.DataFrame(linhas, orient="row", schema=[
        "codigo", "id_ons", "nom_usina", "fonte", "id_estado", "id_subsistema", "nom_agenteoperador", "din_instante", "dia",
        "hora", "val_geracao", "val_disponibilidade", "val_geracaolimitada", "cod_razaorestricao", "perda", "perda_apurada"]
        ).with_columns(pl.col("hora").cast(pl.Int8))
    prog = pl.DataFrame(prog, orient="row", schema=["codigo", "dia", "patamar", "programado"])
    prev = pl.DataFrame(prev, orient="row", schema=["pdp", "dia", "patamar", "previsto", "programado_pdp"])
    sist = pl.DataFrame(sist, orient="row", schema=["dia", "patamar", "id_subsistema", "classe", "mw"])
    return cortes, sist, prog, prev, casar_codigos(prog, prev)


def test_codigos_casados_pela_serie_programada():
    mapa = exemplo(3.0)[-1]
    assert set(zip(mapa["codigo"], mapa["pdp"])) == {("AA", "PAA"), ("BB", "PBB")}


def test_nenhuma_entrada_usa_medicao_posterior_a_d2():
    ponto = pl.DataFrame({"codigo": ["AA", "BB"], "ponto": ["P1", "P1"]})
    a, b = (adicionar(atributos(*exemplo(v))[0], ponto).sort("codigo", "dia", "hora") for v in (3.0, 90.0))
    ultimo = date(2026, 1, 1) + timedelta(days=39)
    antes = pl.col("dia") <= ultimo + timedelta(days=1)       # D e D+1 não podem enxergar o último dia medido
    assert a.filter(antes).select(ENTRADAS).equals(b.filter(antes).select(ENTRADAS))
    depois = pl.col("dia") == ultimo + timedelta(days=2)
    assert not a.filter(depois).select(ENTRADAS).equals(b.filter(depois).select(ENTRADAS))
    assert a.filter(depois)["fc"].null_count() == a.filter(depois).height > 0


def test_previsao_do_tempo_so_de_rodada_da_vespera(monkeypatch):
    pedidos = []

    def falso(s, url, faixa=None):
        pedidos.append(url)
        raise FileNotFoundError(url)
    monkeypatch.setattr(tempo, "pedir", falso)
    for m in tempo.MODELOS:
        assert tempo.baixar_dia(m, date(2024, 1, 2)).startswith("falta")
    assert len(pedidos) == 5 and all("20240101" in u for u in pedidos)      # sempre a rodada do dia anterior


def test_radiacao_e_vento_chegam_na_hora_certa():
    lat, lon = np.array([-10.0]), np.array([-40.0])
    alt = tempo.altura_solar(date(2026, 3, 21), lat, lon)[:, 0]
    assert alt.argmax() in (11, 12) and alt[0] == alt[22] == 0              # sol a pino perto do meio-dia
    campo = np.arange(6, dtype="float32").reshape(1, 2, 3)
    assert tempo.bilinear(campo, np.array([0.5]), np.array([1.5]))[0, 0] == pytest.approx(3.0)


def test_potencial_nao_usa_medicao_posterior_a_d2(monkeypatch):
    """Os modelos de potencial são refeitos por mês, só com dias até dois dias antes do mês."""
    vistos = []

    class Fixo:
        def predict(self, x):
            return np.full(len(x), 0.5)

    def modelo(treino, fonte):
        vistos.append(treino["dia"].max())
        return Fixo(), treino["codigo"].unique().to_list()
    monkeypatch.setattr(potencial, "_modelo", modelo)
    monkeypatch.setattr(potencial.joblib, "dump", lambda *a, **k: None)
    monkeypatch.setattr(potencial, "PASTA", Path(__file__).parent / "nao_existe")
    monkeypatch.setattr(Path, "mkdir", lambda *a, **k: None)
    dias = [date(2026, 1, 1) + timedelta(days=i) for i in range(100)]
    b = pl.DataFrame({"codigo": ["A"] * 100, "dia": dias, "hora": pl.Series([12] * 100, dtype=pl.Int8), "fonte": ["eolica"] * 100, "pot_fc": [0.4] * 100}
                     ).with_columns(pl.lit(1.0).alias(c) for c in potencial.X if c not in ("cod", "hora", "mes"))
    r = potencial.estimar(b)
    assert vistos == [date(2026, 2, 26), date(2026, 3, 29)]
    assert r.filter(pl.col("dia") < date(2026, 3, 1))["pot_prev"].null_count() == 59
