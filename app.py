"""App do piloto: alerta das horas de corte de geração no dia seguinte e estudo de bateria.

Rodar:  streamlit run app.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from cortes.bateria import investimento_maximo, simular

RAIZ = Path(__file__).parent
DADOS = RAIZ / "dados_app"
AZUL, LARANJA = "#257de0", "#f47230"
FONTES = {"eolica": "Eólica", "solar": "Solar"}
SUB = {"NE": "Nordeste", "N": "Norte", "S": "Sul", "SE": "Sudeste/Centro-Oeste"}

st.set_page_config(page_title="Cortes de geração", page_icon="⚡", layout="wide")


@st.cache_data
def ler(nome: str) -> pd.DataFrame:
    d = pd.read_parquet(DADOS / f"{nome}.parquet")
    if "dia" in d:
        d["dia"] = pd.to_datetime(d["dia"])
    return d


@st.cache_data
def relatorio(nome: str) -> dict:
    return json.loads((RAIZ / "relatorios" / f"{nome}.json").read_text(encoding="utf-8"))


@st.cache_data
def historico(codigo: str) -> pd.DataFrame:
    """Série horária completa da usina; hora sem dado vira zero corte e zero espaço para descarga."""
    h = ler("historico")
    h = h[h["codigo"] == codigo].copy()
    h["t"] = h["dia"] + pd.to_timedelta(h["hora"], unit="h")
    h = h.set_index("t")[["geracao", "perda", "limitada"]].asfreq("h")
    vazio = h["geracao"].isna()
    h["limitada"] = h["limitada"].astype("boolean").fillna(True).astype(bool) | vazio
    return h.fillna({"geracao": 0.0, "perda": 0.0})


@st.cache_data(show_spinner="Simulando a bateria...")
def rodar(codigo: str, potencias: tuple, horas: tuple, eficiencia: float) -> dict:
    h = historico(codigo)
    return simular(h["perda"], h["geracao"], h["geracao"].max(), h["limitada"], potencias, horas, eficiencia)


def n(v: float, casas: int = 0) -> str:
    return f"{v:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def pct(v: float, casas: int = 0) -> str:
    return f"{n(100 * v, casas)}%"


def energia(mwh: float) -> str:
    return f"{n(mwh / 1000, 1)} GWh" if mwh >= 10_000 else f"{n(mwh)} MWh"


def faixas(horas) -> str:
    """[8, 9, 10, 14] vira '8h às 11h e 14h às 15h'."""
    blocos = []
    for h in sorted(int(h) for h in horas):
        if blocos and blocos[-1][1] == h:
            blocos[-1][1] = h + 1
        else:
            blocos.append([h, h + 1])
    partes = [f"{a}h às {b}h" for a, b in blocos]
    return " e ".join([", ".join(partes[:-1]), partes[-1]] if len(partes) > 1 else partes)


@st.cache_data
def erro_diario() -> pd.DataFrame:
    """Erro médio da energia prevista por dia, em MWh, e corte médio de cada usina no período medido."""
    d = ler("teste").groupby(["codigo", "dia"])[["perda", "previsto_mw"]].sum()
    d["erro"] = (d["perda"] - d["previsto_mw"]).abs()
    return d.groupby("codigo")[["erro", "perda"]].mean()


def csv(d: pd.DataFrame) -> bytes:
    return d.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")


def ajustar(fig: go.Figure, y: str, x: str = "", altura: int = 320) -> go.Figure:
    fig.update_layout(height=altura, margin=dict(l=0, r=0, t=30, b=0), hovermode="x unified", separators=",.",
                      legend=dict(orientation="h", y=1.12), xaxis_title=x, yaxis_title=y, bargap=0.15)
    fig.update_yaxes(rangemode="tozero")
    return fig


if not (DADOS / "teste.parquet").exists():
    st.error("Dados do app não encontrados em dados_app/. Rode as etapas 01 a 04 descritas no README.")
    st.stop()

usinas = ler("usinas").set_index("codigo")
teste, av = ler("teste"), relatorio("avaliacao")
futuro = ler("proximo_dia") if (DADOS / "proximo_dia.parquet").exists() else None

st.title("Cortes de geração eólica e solar")
st.caption("Avisa, na véspera, em que horas o ONS deve limitar cada usina. "
           "Simula, com os cortes que já aconteceram, quanta energia uma bateria recuperaria. Piloto com dados abertos do ONS e previsões do tempo públicas da NOAA e do ECMWF.")

with st.sidebar:
    st.header("Usina")
    no_app = usinas[usinas.index.isin(teste["codigo"].unique())]
    agente = st.selectbox("Operador", ["Todos", *sorted(no_app["nom_agenteoperador"].dropna().unique())])
    fonte = st.selectbox("Fonte", ["Todas", *FONTES.values()])
    lista = no_app[((agente == "Todos") | (no_app["nom_agenteoperador"] == agente))
                   & ((fonte == "Todas") | (no_app["fonte"].map(FONTES) == fonte))]
    if lista.empty:
        st.info("Este operador não tem usina desta fonte.")
        st.stop()
    perdas = teste[teste["codigo"].isin(lista.index)].groupby("codigo")["perda"].sum()
    ordem = perdas.sort_values(ascending=False).index.tolist()
    usina = st.selectbox("Usina ou conjunto", ordem, help="Em ordem de energia cortada desde agosto de 2026.",
                         format_func=lambda c: f"{usinas.at[c, 'nom_usina']} ({usinas.at[c, 'id_estado']})")
    u = usinas.loc[usina]
    st.caption(f"{FONTES[u.fonte]}, {SUB[u.id_subsistema]}. Operador: {u.nom_agenteoperador}.")

with st.sidebar:
    st.divider()
    curva = {x["limiar"]: x for x in av["por_limiar"]}
    padrao = av["limiar"]
    limiar = st.select_slider("Avisar a partir de que chance", sorted(curva), padrao, format_func=pct)
    st.caption(f"No teste, com este limiar, {pct(curva[limiar]['precisao'])} dos avisos estavam certos e "
               f"{pct(curva[limiar]['recall'])} das horas com corte foram avisadas. Suba para ter menos alarmes falsos.")

aba_dia, aba_bat, aba_teste, aba_modelo, aba_energia = st.tabs(
    ["Aviso de corte", "Bateria", "Avisos e cortes medidos", "Desempenho do aviso", "Detalhes: energia"])

with aba_dia:
    if futuro is None:
        st.info("Não há dia programado sem medição nos dados atuais.")
    else:
        f = futuro[futuro["codigo"].isin(lista.index)]
        dia = f["dia"].iloc[0]
        st.subheader(f"{dia:%d/%m/%Y}")
        st.write("Último dia com programação do ONS nos dados deste app. O corte real ainda não havia sido publicado.")
        por_usina = f.groupby("codigo").agg(pico=("prob", "max"), horas=("prob", lambda p: int((p >= limiar).sum())))
        x = f[f["codigo"] == usina].sort_values("hora")
        k = st.columns(3)
        k[0].metric("Usinas com aviso de corte", f"{(por_usina['horas'] > 0).sum()} de {len(por_usina)}")
        k[1].metric("Horas com aviso, por usina avisada", n(por_usina.loc[por_usina["horas"] > 0, "horas"].mean(), 1) if (por_usina["horas"] > 0).any() else "0")
        k[2].metric("Avisos que são alarme falso", f"{n(10 * (1 - curva[limiar]['precisao']))} em cada 10", help="Medido no teste, com o limiar escolhido ao lado.")
        if x.empty:
            st.info("O ONS não programou esta usina para este dia.")
        else:
            horas = x.loc[x["prob"] >= limiar, "hora"]
            st.markdown(f"#### {u.nom_usina}: " + (f"aviso de corte das {faixas(horas)}" if len(horas) else "sem aviso de corte"))
            fig = go.Figure(go.Bar(x=x["hora"], y=100 * x["prob"], marker_color=[LARANJA if p >= limiar else "#b9c4d0" for p in x["prob"]],
                                   name="Chance de corte", hovertemplate="%{y:.0f}%"))
            fig.add_hline(100 * limiar, line=dict(color="#666666", width=1, dash="dash"))
            ajustar(fig, "chance de corte (%)", "hora do dia").update_yaxes(range=[0, 100])
            st.plotly_chart(fig, width="stretch", key="chance")
            st.caption(f"Em laranja, as horas com aviso. A linha tracejada é o limiar de {pct(limiar)}.")

        st.markdown("#### Comparação com o que já existe")
        nomes = {"média dos últimos 7 dias": "Média dos últimos 7 dias", "corte já embutido na programação do ONS": "Programação do ONS"}
        st.dataframe([{"previsão na véspera": nome, "horas de corte avisadas": pct(m["recall"]), "avisos corretos": pct(m["precisao"]), "alarmes falsos": pct(1 - m["precisao"])}
                      for nome, m in [("Este modelo", av["geral"]), *((r, av["referencias"][c]) for c, r in nomes.items())]], hide_index=True, width="stretch")
        st.caption(f"Medido em {av['dias']} dias que o modelo não tinha visto, com o limiar de aviso de {pct(av['limiar'])}. "
                   "A programação do ONS dá menos alarmes falsos, mas deixa de avisar cerca de 4 em cada 10 horas de corte.")

        st.markdown("#### Todas as usinas filtradas")
        t = por_usina.join(usinas[["nom_usina", "id_estado", "nom_agenteoperador"]]).sort_values(["horas", "pico"], ascending=False)
        t = t[["nom_usina", "id_estado", "nom_agenteoperador", "horas", "pico"]].round({"pico": 2})
        t["pico"] = (100 * t["pico"]).round().astype(int)
        t.columns = ["usina", "UF", "operador", "horas com aviso", "maior chance (%)"]
        st.dataframe(t, hide_index=True, width="stretch", height=320)
        st.download_button("Baixar avisos hora a hora", csv(f.assign(usina=f["codigo"].map(usinas["nom_usina"]), aviso=f["prob"] >= limiar)[["usina", "dia", "hora", "prob", "aviso"]]
                                                                .rename(columns={"prob": "chance"})),
                           f"avisos_corte_{dia:%Y-%m-%d}.csv", "text/csv")

with aba_teste:
    st.write("Avisos dados para dias que o modelo não tinha visto, comparados com os cortes que o ONS apurou depois.")
    c1, c2 = st.columns([1, 2])
    nivel = c1.radio("Mostrar", ["Usina escolhida", "Todas as filtradas"], horizontal=True)
    a, b = teste["dia"].min().date(), teste["dia"].max().date()
    per = c2.date_input("Período", (a, b), min_value=a, max_value=b, format="DD/MM/YYYY")
    if len(per) != 2:
        st.info("Escolha o início e o fim do período.")
    else:
        x = teste[teste["dia"].between(*map(pd.Timestamp, per))]
        x = x[x["codigo"] == usina] if nivel == "Usina escolhida" else x[x["codigo"].isin(lista.index)]
        if x.empty:
            st.info("Sem medições neste período.")
        else:
            x = x.assign(aviso=x["prob"] >= limiar)
            certos = int((x["aviso"] & x["corte"]).sum())
            avisos, cortes = int(x["aviso"].sum()), int(x["corte"].sum())
            k = st.columns(4)
            k[0].metric("Horas com corte", n(cortes), help="Soma das horas de cada usina com perda de pelo menos 5% da capacidade.")
            k[1].metric("Cortes avisados", pct(certos / cortes) if cortes else "sem cortes")
            k[2].metric("Avisos corretos", pct(certos / avisos) if avisos else "sem avisos")
            k[3].metric("Alarmes falsos", pct(1 - certos / avisos) if avisos else "sem avisos")
            d = x.groupby("dia")[["corte", "aviso"]].sum() / x["codigo"].nunique()
            fig = go.Figure([go.Scatter(x=d.index, y=d["corte"], name="Horas com corte", line=dict(color=AZUL, width=2), hovertemplate="%{y:.1f} h"),
                             go.Scatter(x=d.index, y=d["aviso"], name="Horas com aviso", line=dict(color=LARANJA, width=2), hovertemplate="%{y:.1f} h")])
            fig.update_xaxes(tickformat="%d/%m", hoverformat="%d/%m/%Y")
            st.markdown("**Horas por dia**" if nivel == "Usina escolhida" else "**Horas por dia, na média das usinas**")
            st.plotly_chart(ajustar(fig, "horas por dia"), width="stretch", key="serie")
            hh = 100 * x.groupby("hora")[["corte", "aviso"]].mean()
            fig = go.Figure([go.Scatter(x=hh.index, y=hh["corte"], name="Dias com corte", line=dict(color=AZUL, width=2), hovertemplate="%{y:.0f}%"),
                             go.Scatter(x=hh.index, y=hh["aviso"], name="Dias com aviso", line=dict(color=LARANJA, width=2), hovertemplate="%{y:.0f}%")])
            st.markdown("**Em que horas do dia**")
            st.plotly_chart(ajustar(fig, "% dos dias", "hora do dia", 260), width="stretch", key="horas")
            st.download_button("Baixar horas", csv(x.assign(usina=x["codigo"].map(usinas["nom_usina"]))[["usina", "dia", "hora", "aviso", "corte"]]),
                               "avisos_e_cortes.csv", "text/csv")

with aba_bat:
    h = historico(usina)
    st.write(f"Bateria instalada em **{u.nom_usina}**, simulada hora a hora com os cortes medidos de "
             f"{h.index[0]:%d/%m/%Y} a {h.index[-1]:%d/%m/%Y}. Ela só carrega com energia que seria perdida e só entrega "
             "quando o ONS não está limitando a usina.")
    dias = len(h) / 24
    if h["perda"].sum() <= 0:
        st.info("Esta usina não teve energia cortada no período.")
    else:
        cap = float(h["geracao"].max())
        c = st.columns(3)
        pot = c[0].number_input("Potência (MW)", 1.0, max(2.0, float(round(cap))), max(1.0, float(round(cap * 0.2))), 1.0, key=f"pot_{usina}")
        dur = c[1].slider("Duração (horas)", 1, 10, 4)
        ef = c[2].slider("Eficiência de ida e volta (%)", 70, 95, 85, help="Hipótese. Use a do fabricante.") / 100
        r = rodar(usina, (pot,), (float(dur),), ef)
        ano = float(r["entregue_mwh"][0]) * 365 / dias
        k = st.columns(4)
        k[0].metric("Energia cortada no período", energia(r["cortada_mwh"]))
        k[1].metric("Entregue pela bateria", energia(float(r["entregue_mwh"][0])))
        k[2].metric("Parte recuperada", pct(float(r["recuperacao"][0]), 1))
        k[3].metric("Ciclos completos por ano", n(float(r["ciclos"][0]) * 365 / dias))

        c1, c2 = st.columns(2)
        horas = np.array([2.0, 4.0, 8.0])
        pots = np.unique(np.round(np.linspace(0, cap, 11)[1:], 1))
        grade = rodar(usina, tuple(np.repeat(pots, 3)), tuple(np.tile(horas, len(pots))), ef)["recuperacao"].reshape(-1, 3)
        fig = go.Figure([go.Scatter(x=pots, y=100 * grade[:, i], name=f"{hh:.0f} horas", mode="lines", line=dict(color=cor, width=2),
                                    hovertemplate="%{y:.1f}%") for i, (hh, cor) in enumerate(zip(horas, (AZUL, LARANJA, "#00b894")))])
        c1.markdown("**Parte recuperada por tamanho**")
        c1.plotly_chart(ajustar(fig, "% da energia cortada", "potência da bateria (MW)"), width="stretch", key="tamanho")
        entregue = pd.Series(r["entrega"][:, 0], index=h.index).resample("D").sum()
        melhor = entregue[::-1].rolling(7).sum()[::-1].idxmax()
        ini = c2.date_input("Semana a partir de", melhor.date(), h.index[0].date(), h.index[-1].date(), format="DD/MM/YYYY",
                            key=f"semana_{usina}", help="Começa na semana em que a bateria mais entregou.")
        s = slice(pd.Timestamp(ini), pd.Timestamp(ini) + pd.Timedelta(hours=167))
        op = pd.DataFrame({"perda": h["perda"], "carga": r["carga"][:, 0], "entrega": r["entrega"][:, 0]}, index=h.index).loc[s]
        fig = go.Figure([go.Scatter(x=op.index, y=op["perda"], name="Cortada", line=dict(color="#8a8a8a", width=2), hovertemplate="%{y:.1f} MW"),
                         go.Scatter(x=op.index, y=op["carga"], name="Carga", line=dict(color=AZUL, width=2), hovertemplate="%{y:.1f} MW"),
                         go.Scatter(x=op.index, y=op["entrega"], name="Entrega", line=dict(color=LARANJA, width=2), hovertemplate="%{y:.1f} MW")])
        fig.update_xaxes(tickformat="%d/%m", hoverformat="%d/%m %Hh")
        c2.plotly_chart(ajustar(fig, "MW", altura=250), width="stretch", key="semana")

        st.markdown("**Quanto a bateria pode custar**")
        cmo = ler("cmo")
        cmo = cmo[cmo["id_subsistema"] == u.id_subsistema]
        cmo = cmo.set_index(cmo["dia"] + pd.to_timedelta(cmo["hora"], unit="h"))["cmo"].reindex(h.index)
        ent = pd.Series(r["entrega"][:, 0], index=h.index)[cmo.notna()]
        ref = float((ent * cmo.dropna()).sum() / ent.sum()) if ent.sum() > 0 else 0.0
        c = st.columns(3)
        preco = c[0].number_input("Preço da energia entregue (R$/MWh)", 0.0, 3000.0, float(round(ref)), 10.0, key=f"preco_{usina}",
                                  help="Começa no custo marginal médio do ONS nas horas de entrega. Troque pelo preço do seu contrato.")
        anos = c[1].slider("Prazo (anos)", 5, 20, 15)
        juros = c[2].slider("Custo de capital (% ao ano, real)", 0, 20, 10, help="Hipótese. Use a taxa da empresa.") / 100
        teto = investimento_maximo(ano, preco, pot * dur, anos, juros)
        k = st.columns(2)
        k[0].metric("Receita por ano", f"R$ {n(ano * preco / 1e6, 2)} mi")
        k[1].metric("Custo máximo que se paga", f"R$ {n(teto)} por kWh")
        st.caption("Compare o custo máximo com a cotação do fornecedor. A conta repete os cortes deste período todos os anos e não inclui "
                   "impostos, operação, desgaste da bateria, compensação paga por cortes nem outras receitas, como reserva de potência.")

with aba_modelo:
    g, ic = av["geral"], av["ic95"]
    ini, fim = (pd.Timestamp(av[c]) for c in ("teste_inicio", "teste_fim"))
    st.write(f"Medido de {ini:%d/%m/%Y} a {fim:%d/%m/%Y}, em {av['usinas']} usinas ou conjuntos e {av['dias']} dias que "
             "ficaram fora do treino de cada previsão. Corte relevante é a hora com perda de pelo menos 5% da capacidade da usina.")
    faixa = lambda c: f"IC 95%: {pct(ic[c][0])} a {pct(ic[c][1])}"
    k = st.columns(3)
    k[0].metric("Cortes avisados (recall)", pct(g["recall"]), help=faixa("recall"))
    k[1].metric("Avisos corretos (precisão)", pct(g["precisao"]), help=faixa("precisao"))
    k[2].metric("Alarmes falsos", pct(1 - g["precisao"]))

    def linha(nome: str, m: dict) -> dict:
        return {"": nome, "cortes avisados": pct(m["recall"]), "avisos corretos": pct(m["precisao"]), "alarmes falsos": pct(1 - m["precisao"]),
                "precisão média (AP)": n(m["ap"], 2)}

    def linha_energia(nome: str, m: dict) -> dict:
        return {"": nome, "erro por usina e dia": pct(m["wape_usina_dia"]), "erro no total do país por dia": pct(m["wape_pais_dia"]),
                "previsto a mais ou a menos": f"{100 * m['vies']:+.0f}%"}

    comparados = [("Modelo", g), ("Versão 3, com três previsões do tempo", relatorio("avaliacao_v3")["geral"]),
                  ("Versão 2, sem previsão do tempo", relatorio("avaliacao_v2")["geral"]), ("Versão 1", relatorio("avaliacao_v1")["geral"]),
                  *((a[0].upper() + a[1:], m) for a, m in av["referencias"].items())]
    recortes = [*((FONTES[f], m) for f, m in av["por_fonte"].items()), *((f"{m[5:]}/{m[:4]}", v) for m, v in av["por_mes"].items())]
    st.subheader("Contra previsões simples")
    st.dataframe([linha(*c) for c in comparados], hide_index=True, width="stretch")
    st.subheader("Por fonte e por mês")
    st.dataframe([linha(*c) for c in recortes], hide_index=True, width="stretch")
    st.subheader("A chance prevista é confiável?")
    c = pd.DataFrame(av["calibracao"])
    fig = go.Figure([go.Scatter(x=[0, 100], y=[0, 100], name="Ideal", mode="lines", line=dict(color="#8a8a8a", width=1, dash="dash"), hoverinfo="skip"),
                     go.Scatter(x=100 * c["previsto"], y=100 * c["real"], name="Modelo", mode="lines+markers", line=dict(color=AZUL, width=2),
                                marker=dict(size=8), hovertemplate="ocorreu em %{y:.0f}%")])
    st.plotly_chart(ajustar(fig, "horas com corte (%)", "chance prevista (%)"), width="stretch", key="calibracao")
    st.subheader("Limites")
    st.markdown("- Prevê a decisão do ONS a partir da programação da véspera. Falhas de linha e mudanças no próprio dia não são previsíveis aqui.\n"
                "- O ONS revisa os cortes depois de publicar. As medidas usam a versão baixada, não a que existia em cada véspera.\n"
                "- Mudanças de regra do ONS, novas linhas e novas usinas exigem treinar de novo. O comando atualizar.py refaz o modelo a cada 31 dias.")

with aba_energia:
    st.warning(f"**A energia prevista por usina não é precisa: o erro é de {pct(g['wape_usina_dia'])}.** A cada 100 MWh cortados, a previsão erra em média "
               f"{n(100 * g['wape_usina_dia'])} MWh, para mais ou para menos. Não use para liquidar contrato nem para prometer quanto uma usina vai perder no dia.")
    st.write("A simulação da bateria não usa estes números: ela parte dos cortes que já aconteceram.")
    erro = erro_diario()
    if futuro is not None:
        f = futuro[futuro["codigo"].isin(lista.index)]
        st.subheader(f"Estimativa para {f['dia'].iloc[0]:%d/%m/%Y}")
        e = f.groupby("codigo")["previsto_mw"].sum().rename("previsto").to_frame().join(erro).join(usinas[["nom_usina", "id_estado"]])
        e = e.sort_values("previsto", ascending=False)[["nom_usina", "id_estado", "previsto", "erro", "perda"]].round(0)
        e.columns = ["usina", "UF", "corte estimado (MWh)", "erro médio por dia (MWh)", "corte médio por dia (MWh)"]
        st.dataframe(e, hide_index=True, width="stretch", height=320)
    st.subheader(f"Estimado e medido: {u.nom_usina}")
    d = teste[teste["codigo"] == usina].groupby("dia")[["perda", "previsto_mw"]].sum()
    fig = go.Figure([go.Scatter(x=d.index, y=d["perda"], name="Medido", line=dict(color=AZUL, width=2), hovertemplate="%{y:,.0f} MWh"),
                     go.Scatter(x=d.index, y=d["previsto_mw"], name="Estimado na véspera", line=dict(color=LARANJA, width=2), hovertemplate="%{y:,.0f} MWh")])
    fig.update_xaxes(tickformat="%d/%m", hoverformat="%d/%m/%Y")
    st.plotly_chart(ajustar(fig, "MWh por dia"), width="stretch", key="energia")
    st.subheader("Erro da energia no teste")
    st.dataframe([linha_energia(*c) for c in comparados + recortes], hide_index=True, width="stretch")
