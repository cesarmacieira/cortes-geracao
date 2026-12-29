"""Gera os arquivos que o app lê. Usado pela avaliação (etapa 4) e pela atualização diária."""
from __future__ import annotations

from datetime import date, timedelta

import joblib
import polars as pl

import config as C
from cortes.base import ATRASO
from cortes.nivel import nivelar

E = pl.col
ORDEM = ["codigo", "dia", "hora"]


def _r(c: str, casas: int) -> pl.Expr:
    return E(c).cast(pl.Float32).round(casas)


def _gravar(d: pl.DataFrame, nome: str) -> None:
    """Grava ao lado e troca no fim, para o app nunca ler um arquivo pela metade."""
    C.DADOS_APP.mkdir(exist_ok=True)
    tmp = C.DADOS_APP / f"{nome}.tmp"
    d.write_parquet(tmp, compression="zstd")
    tmp.replace(C.DADOS_APP / f"{nome}.parquet")


def com_previsao(d: pl.DataFrame, modelo) -> pl.DataFrame:
    prob, mw = modelo.prever(d)
    return d.with_columns(prob=pl.Series(prob), previsto_base=pl.Series(mw))


def gravar_teste(t: pl.DataFrame) -> None:
    _gravar(t.select(*ORDEM, _r("perda", 2), _r("previsto_mw", 2), _r("previsto_base", 2), _r("prob", 3), "corte").sort(ORDEM), "teste")


def gravar_mensal(medidos: pl.DataFrame) -> None:
    """Totais por usina, mês e hora do dia, desde outubro de 2024, para a página de panorama."""
    _gravar(medidos.group_by("codigo", mes=E("dia").dt.truncate("1mo"), hora="hora").agg(
        _r("geracao", 6).sum().round(1), _r("perda", 6).sum().round(1), horas_corte=E("corte").sum().cast(pl.Int16), horas=pl.len().cast(pl.Int16))
        .sort("codigo", "mes", "hora"), "mensal")


def treinar_final(base: pl.DataFrame, novo) -> tuple:
    """Treina com todos os dias medidos e guarda até que dia o modelo aprendeu."""
    medidos = base.filter(E("fc").is_not_null())
    pacote = {"modelo": novo.treinar(medidos), "treinado_ate": medidos["dia"].max()}
    C.MODELOS.mkdir(exist_ok=True)
    joblib.dump(pacote, C.MODELOS / "previsor.joblib", compress=3)
    return pacote


def carregar() -> dict:
    return joblib.load(C.MODELOS / "previsor.joblib")


def gravar_app(base: pl.DataFrame, pacote: dict) -> date | None:
    """Próximo dia, dias já previstos e medidos depois do treino, histórico da bateria e cadastro."""
    medidos, fut = base.filter(E("fc").is_not_null()), base.filter(E("fc").is_null())
    fim = medidos["dia"].max()
    # Dias posteriores ao treino: o modelo nunca os viu, então servem de medida em uso real
    t = pl.read_parquet(C.DADOS_APP / "teste.parquet")
    novos = medidos.filter(E("dia") >= pacote["treinado_ate"] + timedelta(days=ATRASO))
    if novos.height:
        antes, novos = t.filter(E("dia") < novos["dia"].min()), com_previsao(novos, pacote["modelo"])
        junto = pl.concat([antes.drop("previsto_mw"), novos.select([c for c in t.columns if c != "previsto_mw"])], how="vertical_relaxed")
        t = pl.concat([antes, nivelar(novos, junto).select(t.columns)], how="vertical_relaxed")
        gravar_teste(t)
    alvo = None
    if fut.height:
        alvo = fut["dia"].max()
        _gravar(nivelar(com_previsao(fut.filter(E("dia") == alvo), pacote["modelo"]), t).select(
            *ORDEM, "cap", _r("previsto", 1), _r("programado", 1), _r("previsto_mw", 2), _r("prob", 3)).sort(ORDEM), "proximo_dia")
    else:
        (C.DADOS_APP / "proximo_dia.parquet").unlink(missing_ok=True)
    _gravar(medidos.filter(E("dia") > fim - timedelta(days=365)).select(
        *ORDEM, _r("geracao", 2), _r("perda", 2), _r("cap", 1), limitada=E("limitada") > 0).sort(ORDEM), "historico")
    gravar_mensal(medidos)
    _gravar(pl.read_parquet(C.PROCESSADOS / "usinas.parquet"), "usinas")
    _gravar(pl.read_parquet(C.PROCESSADOS / "cmo.parquet").filter(E("dia") > fim - timedelta(days=365)), "cmo")
    return alvo
