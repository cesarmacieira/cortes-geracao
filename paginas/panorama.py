"""Panorama dos cortes já medidos pelo ONS: quanto, onde e em que horas. Não usa previsão."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from comum import AZUL, FONTES, LARANJA, ajustar, csv, energia, ler, n, pct
from estilo import topo

topo("Panorama dos cortes", "Quanto, onde e em que horas o ONS já cortou a geração eólica e solar. Esta página mostra só medições, sem previsão.")

usinas = ler("usinas").set_index("codigo")
m = ler("mensal").join(usinas[["nom_usina", "fonte", "id_estado", "id_subsistema", "nom_agenteoperador", "lat", "lon"]], on="codigo")
# Gravadas em 16 bits para o arquivo ficar pequeno; nas contas, 100 x horas não cabe nesse tamanho
m = m.astype({"horas_corte": "int64", "horas": "int64"})
meses = sorted(m["mes"].unique())
nome_mes = lambda t: f"{pd.Timestamp(t):%m/%Y}"

c1, c2, c3 = st.columns([2, 1, 1])
st.session_state.setdefault("pan_periodo", (meses[-12], meses[-1]))
ini, fim = c1.select_slider("Período", meses, format_func=nome_mes, key="pan_periodo")
fonte = c2.selectbox("Fonte", ["Todas", *FONTES.values()], key="pan_fonte")
estado = c3.selectbox("Estado", ["Todos", *sorted(m["id_estado"].unique())], key="pan_estado")
x = m[m["mes"].between(ini, fim) & ((fonte == "Todas") | (m["fonte"].map(FONTES) == fonte)) & ((estado == "Todos") | (m["id_estado"] == estado))]
if x.empty or x["perda"].sum() <= 0:
    st.info("Não há cortes medidos com estes filtros.")
    st.stop()

parte = lambda d: d["perda"] / (d["perda"] + d["geracao"])
tot = x[["perda", "geracao", "horas_corte", "horas"]].sum()
k = st.columns(4)
k[0].metric("Energia cortada", energia(tot["perda"]))
k[1].metric("Parte da geração possível", pct(parte(tot), 1), help="Energia cortada dividida pela soma da energia gerada e da cortada.")
k[2].metric("Horas com corte relevante", pct(tot["horas_corte"] / tot["horas"]), help="Horas de cada usina com perda de pelo menos 5% da capacidade.")
k[3].metric("Usinas ou conjuntos", n(x["codigo"].nunique()))

st.subheader("Energia cortada por mês")
g = x.groupby(["mes", "fonte"])["perda"].sum().unstack(fill_value=0) / 1000
fig = go.Figure([go.Bar(x=g.index, y=g[f], name=FONTES[f], marker=dict(color=cor, line=dict(color="white", width=1)), hovertemplate="%{y:,.0f} GWh")
                 for f, cor in (("eolica", AZUL), ("solar", LARANJA)) if f in g])
fig.update_layout(barmode="stack")
fig.update_xaxes(tickformat="%m/%Y", hoverformat="%m/%Y")
st.plotly_chart(ajustar(fig, "GWh").update_yaxes(tickformat=",d"), width="stretch", key="mes")
st.caption(f"O último mês pode estar incompleto: os dados vão até {ler('historico')['dia'].max():%d/%m/%Y}.")

c1, c2 = st.columns(2)
hh = x.groupby("hora")[["horas_corte", "horas"]].sum()
fig = go.Figure(go.Bar(x=hh.index, y=100 * hh["horas_corte"] / hh["horas"], marker_color=AZUL, hovertemplate="%{y:.0f}%", name="Com corte"))
c1.subheader("Em que horas do dia")
c1.plotly_chart(ajustar(fig, "% das horas com corte", "hora do dia", 340), width="stretch", key="hora")
uf = x.groupby("id_estado")[["perda", "geracao"]].sum().sort_values("perda")
fig = go.Figure(go.Bar(y=uf.index, x=uf["perda"] / 1000, orientation="h", marker_color=AZUL, customdata=100 * parte(uf), name="",
                       hovertemplate="%{x:,.0f} GWh, %{customdata:.0f}% da geração possível"))
c2.subheader("Em que estados")
c2.plotly_chart(ajustar(fig, "", "GWh cortados", 340).update_layout(hovermode="closest").update_xaxes(tickformat=",d"), width="stretch", key="uf")

st.subheader("Onde ficam as usinas mais cortadas")
p = x.groupby("codigo").agg(perda=("perda", "sum"), geracao=("geracao", "sum"), horas_corte=("horas_corte", "sum"), horas=("horas", "sum")).join(usinas)
p["parte"] = 100 * parte(p)
p["horas_pct"] = 100 * p["horas_corte"] / p["horas"]
v = p.dropna(subset=["lat", "lon"])
fig = go.Figure(go.Scattermap(lat=v["lat"], lon=v["lon"], text=v["nom_usina"], customdata=v[["perda", "parte"]] / [1000, 1], mode="markers",
                              marker=dict(size=7 + 28 * (v["perda"] / v["perda"].max()) ** 0.5, color=v["parte"], colorscale=[[0, "#cfe3ea"], [1, "#00435f"]], cmin=0,
                                          opacity=0.85, colorbar=dict(title=dict(text="% da geração possível que foi cortada", side="top"), orientation="h", thickness=12, x=0.5, xanchor="center", y=-0.02, yanchor="top")),
                              hovertemplate="<b>%{text}</b><br>%{customdata[0]:,.1f} GWh cortados<br>%{customdata[1]:.0f}% da geração possível<extra></extra>"))
centro = dict(lat=float(v["lat"].mean()), lon=float(v["lon"].mean())) if len(v) else dict(lat=-12, lon=-42)
fig.update_layout(height=580, margin=dict(l=0, r=0, t=0, b=75), paper_bgcolor="rgba(0,0,0,0)", separators=",.", map=dict(style="carto-positron", center=centro, zoom=3.6 if estado == "Todos" else 5.5))
st.plotly_chart(fig, width="stretch", key="mapa")
st.caption("O tamanho do ponto indica a energia cortada. A cor indica a parte da geração possível que foi cortada.")

t = p.sort_values("perda", ascending=False)[["nom_usina", "fonte", "id_estado", "nom_agenteoperador", "perda", "parte", "horas_pct"]].copy()
t["fonte"], t["perda"] = t["fonte"].map(FONTES), (t["perda"] / 1000).round(1)
t[["parte", "horas_pct"]] = t[["parte", "horas_pct"]].round(1)
t.columns = ["usina", "fonte", "UF", "operador", "energia cortada (GWh)", "% da geração possível", "% das horas com corte"]
st.dataframe(t, hide_index=True, width="stretch", height=360)
st.download_button("Baixar tabela", csv(t), "panorama_cortes.csv", "text/csv")
st.caption("Fonte: elaboração própria, com dados de restrição de operação do ONS (2026).")
