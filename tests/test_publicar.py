"""Simula alguns dias de uso: dias medidos depois do treino entram na comparação, sem repetir nem perder dia."""
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import config as C
from cortes import publicar
from cortes.nivel import fatores, nivelar


class Fixo:
    def __init__(self, mw):
        self.mw = mw

    def prever(self, d):
        return np.full(d.height, 0.5), np.full(d.height, self.mw)


def base(ultimo: date, futuro: bool = True) -> pl.DataFrame:
    ini = date(2026, 12, 1)
    dias = [ini + timedelta(days=i) for i in range((ultimo - ini).days + 1 + futuro)]
    n = len(dias)
    perda = [1.0] * (n - futuro) + [None] * futuro
    return pl.DataFrame({"codigo": ["A"] * n, "dia": dias, "hora": pl.Series([10] * n, dtype=pl.Int8), "cap": [50.0] * n,
                         "geracao": perda, "perda": perda, "limitada": perda, "fc": perda, "corte": [p and True for p in perda],
                         "previsto": [20.0] * n, "programado": [15.0] * n})


@pytest.fixture
def pastas(monkeypatch):
    pasta = tempfile.TemporaryDirectory()
    tmp_path = Path(pasta.name)
    for p in ("DADOS_APP", "PROCESSADOS"):
        monkeypatch.setattr(C, p, tmp_path / p)
        (tmp_path / p).mkdir()
    pl.DataFrame({"codigo": ["A"]}).write_parquet(C.PROCESSADOS / "usinas.parquet")
    pl.DataFrame({"dia": [date(2026, 12, 27)], "cmo": [1.0]}).write_parquet(C.PROCESSADOS / "cmo.parquet")
    t = base(date(2026, 12, 27), futuro=False)
    publicar.gravar_teste(nivelar(publicar.com_previsao(t, Fixo(1))))
    yield
    pasta.cleanup()


def test_uso_diario(pastas):
    pacote = {"modelo": Fixo(2), "treinado_ate": date(2026, 12, 27)}
    assert publicar.gravar_app(base(date(2026, 12, 27)), pacote) == date(2026, 12, 28)
    for _ in range(2):      # rodar duas vezes no mesmo dia não duplica
        assert publicar.gravar_app(base(date(2026, 12, 31)), pacote) == date(2027, 1, 1)
    t = pl.read_parquet(C.DADOS_APP / "teste.parquet")
    assert t["dia"].is_unique().all() and t["dia"].max() == date(2026, 12, 31)
    assert t.filter(pl.col("dia") <= date(2026, 12, 27))["previsto_mw"].unique().to_list() == [1.0]
    assert t.filter(pl.col("dia") >= date(2026, 12, 29))["previsto_base"].unique().to_list() == [2.0]


def test_sem_programacao_nova_remove_a_previsao_velha(pastas):
    pacote = {"modelo": Fixo(2), "treinado_ate": date(2026, 12, 27)}
    publicar.gravar_app(base(date(2026, 12, 27)), pacote)
    assert publicar.gravar_app(base(date(2026, 12, 28), futuro=False), pacote) is None
    assert not (C.DADOS_APP / "proximo_dia.parquet").exists()


def test_correcao_de_nivel_usa_so_ate_d2():
    dias = [date(2026, 1, 1) + timedelta(days=i) for i in range(60)]
    h = pl.DataFrame({"dia": dias, "perda": [2.0] * 60, "previsto_base": [1.0] * 60})
    f = fatores(h, dias)["fator"].to_list()
    assert f[0] == f[1] == 1 and 1 < f[2] < f[30] < f[59] < 2          # começa neutra e se aproxima do erro medido
    x = h.with_columns(perda=pl.when(pl.col("dia") >= dias[39]).then(500.0).otherwise(pl.col("perda")))
    assert fatores(x, dias[:41]).equals(fatores(h, dias[:41]))          # o dia D-1 não influencia o dia D
    assert fatores(x, [dias[41]])["fator"][0] > f[41]
