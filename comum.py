"""Leitura de dados, formatação de números e estilo dos gráficos, usados por todas as páginas do app."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

RAIZ = Path(__file__).parent
DADOS = RAIZ / "dados_app"
AZUL, LARANJA, ROXO, CINZA = "#0077a8", "#d97706", "#6d4fc4", "#7d8f96"     # vento, sol, bateria e apoio
FONTES = {"eolica": "Eólica", "solar": "Solar"}
SUB = {"NE": "Nordeste", "N": "Norte", "S": "Sul", "SE": "Sudeste/Centro-Oeste"}


@st.cache_data
def ler(nome: str) -> pd.DataFrame:
    d = pd.read_parquet(DADOS / f"{nome}.parquet")
    for c in ("dia", "mes"):
        if c in d:
            d[c] = pd.to_datetime(d[c])
    return d


@st.cache_data
def relatorio(nome: str) -> dict:
    return json.loads((RAIZ / "relatorios" / f"{nome}.json").read_text(encoding="utf-8"))


def n(v: float, casas: int = 0) -> str:
    return f"{v:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def pct(v: float, casas: int = 0) -> str:
    return f"{n(100 * v, casas)}%"


def energia(mwh: float) -> str:
    if mwh >= 1_000_000:
        return f"{n(mwh / 1e6, 1)} TWh"
    return f"{n(mwh / 1000, 1)} GWh" if mwh >= 10_000 else f"{n(mwh)} MWh"


def csv(d: pd.DataFrame) -> bytes:
    return d.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")


def ajustar(fig: go.Figure, y: str, x: str = "", altura: int = 320) -> go.Figure:
    fig.update_layout(height=altura, margin=dict(l=8, r=8, t=34, b=8), hovermode="x unified", separators=",.",
                      legend=dict(orientation="h", y=1.12), xaxis_title=x, yaxis_title=y, bargap=0.15,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Barlow, sans-serif", size=14, color="#12303d"))
    fig.update_yaxes(rangemode="tozero")
    tinta = dict(tickfont=dict(color="#3f5a66", size=13), title_font=dict(color="#3f5a66", size=14))
    fig.update_xaxes(**tinta).update_yaxes(**tinta)
    return fig
