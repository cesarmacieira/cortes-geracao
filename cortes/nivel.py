"""Corrige o nível da energia prevista pelo que o próprio modelo errou até D-2, com mais peso para os dias recentes."""
from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from cortes.base import ATRASO

MEIA_VIDA, FREIO = 14, 10      # dias: o peso cai pela metade a cada 14; o freio puxa a correção para 1


def fatores(hist: pl.DataFrame, dias: list[date]) -> pl.DataFrame:
    """hist: dia, perda (MWh) e previsto_base (MWh). Devolve o multiplicador de cada dia pedido."""
    d = hist.filter(pl.col("perda").is_not_null()).group_by("dia").agg(pl.col("perda", "previsto_base").sum().cast(pl.Float64)).sort("dia")
    medidos, real, prev = d["dia"].to_numpy().astype("datetime64[D]"), d["perda"].to_numpy(), d["previsto_base"].to_numpy()
    saida = []
    for x in dias:
        idade = (np.datetime64(x) - medidos).astype(int) - ATRASO
        v = idade >= 0
        peso = 0.5 ** (idade[v] / MEIA_VIDA)
        r, p = (peso * real[v]).sum(), (peso * prev[v]).sum()
        freio = FREIO * prev[v].mean() if v.any() else 0.0
        saida.append(float((r + freio) / (p + freio)) if p > 0 else 1.0)
    return pl.DataFrame({"dia": dias, "fator": saida}, schema={"dia": pl.Date, "fator": pl.Float64})


def nivelar(d: pl.DataFrame, hist: pl.DataFrame | None = None) -> pl.DataFrame:
    """Acrescenta previsto_mw. Sem hist, usa os próprios dias anteriores de d."""
    f = fatores(d if hist is None else hist, d["dia"].unique().sort().to_list())
    return d.drop("previsto_mw", strict=False).join(f, on="dia", how="left", maintain_order="left").with_columns(
        previsto_mw=pl.col("previsto_base") * pl.col("fator")).drop("fator")
