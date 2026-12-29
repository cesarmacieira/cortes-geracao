"""Identidade visual do app: noite, vento e sol. Cabeçalho ilustrado, cartões e faixa das 24 horas."""
from __future__ import annotations

from base64 import b64encode
from html import escape

import streamlit as st

CSS = """
<style>
[data-testid="stHeader"] {background: #f5f8f8; border-bottom: 1px solid #cfdcdf;}
.block-container {padding-top: 4.6rem; max-width: 1280px;}
h2, h3, h4 {letter-spacing: .005em;}
h3 {border-left: 5px solid #d97706; padding: 0 0 0 .6rem !important; margin: .9rem 0 .7rem !important;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"], [data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {color: #c3d6dc !important; opacity: 1;}
[data-testid="stMain"] [data-testid="stCaptionContainer"], [data-testid="stMain"] [data-testid="stCaptionContainer"] * {color: #4a626d !important; opacity: 1;}

.topo {container-type: inline-size; position: relative; overflow: hidden; border-radius: 6px; min-height: 176px; padding: 2rem 2.2rem 1.8rem; margin-bottom: .6rem;
       background: linear-gradient(100deg, #0e2c3a 0%, #0f4a60 55%, #2a7d8f 78%, #f0a83c 118%); color: #fff;}
.topo img {position: absolute; right: 0; bottom: 0; height: 100%; width: auto; max-width: none; -webkit-mask-image: linear-gradient(90deg, transparent, #000 22%); mask-image: linear-gradient(90deg, transparent, #000 22%);}
.topo .txt {position: relative; max-width: 62%;}
.topo h1 {color: #fff; font-size: clamp(2rem, 3.7cqi, 2.7rem); text-wrap: balance; line-height: 1.1; font-weight: 700; padding: 0; margin: 0 0 .5rem;}
.topo p {color: #e3f0f3; font-size: 1.08rem; line-height: 1.45; margin: 0;}
/* com pouco espaço, o desenho fica apagado atrás do texto */
@container (max-width: 800px) {.topo img {opacity: .16;} .topo .txt {max-width: 100%;}}
@media (max-width: 760px) {.topo {padding: 1.4rem 1.2rem;} .topo .txt {max-width: 100%;} .topo img {opacity: .18;} .topo h1 {font-size: 2rem;}}

[data-testid="stMetric"] {background: #fff; border: 1px solid #cfdcdf; border-top: 4px solid #0077a8; border-radius: 4px; padding: .8rem 1rem .7rem;}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] *, [data-testid="stMetricValue"], [data-testid="stMetricValue"] * {white-space: normal !important; overflow: visible !important; text-overflow: clip !important;}
[data-testid="stMetricValue"] {font-family: "Barlow Condensed", sans-serif; font-weight: 600;}
[data-testid="stPlotlyChart"], [data-testid="stDataFrame"] {background: #fff; border-radius: 4px;}
[data-testid="stTabs"] [role="tab"] p {font-size: 1.02rem; font-weight: 600;}

.dia {display: grid; grid-template-columns: repeat(24, minmax(0, 1fr)); gap: 3px; margin: .3rem 0 .4rem;}
.dia div {border-radius: 3px; padding: .5rem 0 .4rem; text-align: center; background: #dce7ea; color: #12303d; line-height: 1.15;}
.dia div.sim {background: #ffb84d; box-shadow: inset 0 -5px 0 #b45309;}
.dia b {display: block; font-family: "Barlow Condensed", sans-serif; font-size: 1.15rem;}
.dia span {font-size: .74rem;}
.horarios {container-type: inline-size;}
@container (max-width: 935px) {.dia {grid-template-columns: repeat(12, minmax(0, 1fr));}}
@container (max-width: 465px) {.dia {grid-template-columns: repeat(8, minmax(0, 1fr));}}
@container (max-width: 309px) {.dia {grid-template-columns: repeat(6, minmax(0, 1fr));}}

.passo {background: #fff; border: 1px solid #cfdcdf; border-radius: 4px; padding: 1rem 1.1rem; height: 100%;}
.passo b.num {display: inline-block; font-family: "Barlow Condensed", sans-serif; font-size: 1.9rem; line-height: 1; color: #b45309; margin-bottom: .3rem;}
.passo h5 {margin: 0 0 .3rem; padding: 0; font-size: 1.2rem;}
.passo p {margin: 0; line-height: 1.45;}
.passos {display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: .8rem; margin: .4rem 0 1rem;}
.rodape {border-top: 1px solid #cfdcdf; margin-top: 2.5rem; padding-top: .8rem; font-size: .88rem; color: #3f5a66;}
[data-testid="stTabs"] [role="tablist"] {flex-wrap: wrap; row-gap: .25rem}
[data-testid="stTabs"] [role="tab"] {min-height: 2.5rem}
@media (min-width: 769px) {
  [data-testid="stSidebar"] {transition: none !important}
  [data-testid="stMainBlockContainer"] {padding-inline: clamp(1.5rem, 3vw, 3rem)}
  .st-key-atalhos {display: none}
}
@media (max-width: 768px) {
  .st-key-atalhos {display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .25rem;
    border-bottom: 1px solid var(--st-border-color, #b9c5c6); padding-bottom: .5rem}
  .st-key-atalhos > div {width: 100%}
  .st-key-atalhos p {white-space: normal; overflow-wrap: anywhere}
  .st-key-atalhos a {min-height: 2.5rem}
}
[data-testid="stSidebarNav"] a[aria-current="page"] {font-weight: 600; box-shadow: inset 3px 0 var(--st-primary-color)}
</style>
"""


def _torre(x: float, base: float, alt: float, raio: float, atraso: float) -> str:
    y = base - alt
    pas = "".join(f'<path transform="rotate({a} {x} {y})" d="M{x - raio * .05} {y} Q{x - raio * .1} {y - raio * .4} {x} {y - raio} Q{x + raio * .05} {y - raio * .4} {x + raio * .04} {y}Z"/>'
                  for a in (0, 120, 240))
    return (f'<path d="M{x - 2.4} {base} L{x - 1} {y} L{x + 1} {y} L{x + 2.4} {base}Z" fill="#dcebef"/>'
            f'<g class="pas" fill="#fff" style="transform-origin:{x}px {y}px;animation-delay:-{atraso}s">{pas}</g><circle cx="{x}" cy="{y}" r="2.6" fill="#0e2c3a"/>')


def _desenho() -> str:
    placas = "".join(f'<path d="M{x} 192 l10 -20 h34 l-10 20z" fill="#12475c" stroke="#8cc3d1" stroke-width="1"/>'
                     f'<path d="M{x + 5} 182 h34 M{x + 11.3} 192 l10 -20 M{x + 22.6} 192 l10 -20" stroke="#8cc3d1" stroke-width=".7" fill="none"/>' for x in (250, 296, 342))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="840" height="420" viewBox="0 0 420 210">'
            '<style>.pas{animation:gira 14s linear infinite}@keyframes gira{to{transform:rotate(360deg)}}@media(prefers-reduced-motion:reduce){.pas{animation:none}}</style>'
            '<circle cx="338" cy="92" r="42" fill="#ffc861"/><circle cx="338" cy="92" r="60" fill="#ffc861" opacity=".22"/>'
            '<path d="M0 190 Q90 150 190 178 T420 160 V210 H0Z" fill="#0c3a4c"/>'
            + _torre(70, 178, 112, 52, 0) + _torre(140, 180, 86, 40, 5) + _torre(205, 184, 126, 58, 9) + placas + '<path d="M0 200 Q160 184 420 194 V210 H0Z" fill="#0a2430"/></svg>')


DESENHO = "data:image/svg+xml;base64," + b64encode(_desenho().encode()).decode()


def topo(titulo: str, frase: str) -> None:
    """Cabeçalho ilustrado de cada página."""
    st.html(f'<div class="topo"><img src="{DESENHO}" alt=""><div class="txt"><h1>{escape(titulo)}</h1><p>{escape(frase)}</p></div></div>')


def dia(horas, chances, limiar: float) -> None:
    """Faixa das 24 horas: em destaque, as horas com aviso de corte."""
    cel = "".join(f'<div class="{"sim" if p >= limiar else ""}" title="De {h}h a {h + 1}h: {100 * p:.0f}% de chance de corte"><b>{h}h</b><span>{100 * p:.0f}%</span></div>' for h, p in zip(horas, chances))
    st.html(f'<div class="horarios"><div class="dia">{cel}</div></div>')


def passos(itens: list[tuple[str, str]]) -> None:
    st.html('<div class="passos">' + "".join(f'<div class="passo"><b class="num">{i}</b><h5>{escape(t)}</h5><p>{escape(p)}</p></div>' for i, (t, p) in enumerate(itens, 1)) + "</div>")


def rodape() -> None:
    st.html('<div class="rodape">Dados do setor elétrico: ONS, licença CC BY. Previsões do tempo: NOAA, domínio público, e ECMWF, licença CC BY 4.0. Autor: César Macieira.</div>')
