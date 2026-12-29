"""Figuras do relatório técnico, salvas em documentacao/figuras. A página do app usa os mesmos arquivos."""
from __future__ import annotations

from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

import config as C
from documentacao.conteudo import D2, FIGURAS, M7, PROG, SECOES, av, bat, g

AZUL, LARANJA, ROXO, CINZA, TINTA = "#0077a8", "#d97706", "#6d4fc4", "#7d8f96", "#222222"
plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#999999",
                     "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e6e6e6", "axes.axisbelow": True, "text.color": TINTA, "axes.labelcolor": TINTA,
                     "xtick.color": TINTA, "ytick.color": TINTA, "legend.frameon": False})
E = pl.col


def salvar(fig, nome: str) -> None:
    fig.savefig(FIGURAS / nome, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def barras(nome, rotulos, series, y, casas=0, altura=3.0, x="") -> None:
    fig, ax = plt.subplots(figsize=(6.3, altura))
    larg = 0.8 / len(series)
    for i, (leg, v, cor) in enumerate(series):
        b = ax.bar(np.arange(len(rotulos)) + (i - (len(series) - 1) / 2) * larg, v, larg * 0.94, color=cor, label=leg)
        ax.bar_label(b, [f"{z:.{casas}f}".replace(".", ",") for z in v], fontsize=8, padding=2)
    ax.set_xticks(range(len(rotulos)), rotulos)
    ax.set(ylabel=y, xlabel=x)
    ax.tick_params(length=0)
    if len(series) > 1:
        ax.legend(ncols=len(series), loc="lower center", bbox_to_anchor=(0.5, 1.0))
    salvar(fig, nome)


def caixa(ax, x, y, l, a, titulo, linhas="", cor=AZUL) -> None:
    ax.add_patch(FancyBboxPatch((x, y), l, a, boxstyle="round,pad=0,rounding_size=0.08", fc="white", ec=cor, lw=1.4))
    ax.text(x + l / 2, y + a - 0.16, titulo, ha="center", va="top", weight="bold", fontsize=8.5)
    ax.text(x + l / 2, y + a - 0.42, linhas, ha="center", va="top", fontsize=7.8, linespacing=1.3)


def seta(ax, a, b) -> None:
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=10, color="#555555", lw=1.1, shrinkA=1, shrinkB=1))


def fluxo() -> None:
    fig, ax = plt.subplots(figsize=(6.3, 4.3))
    ax.set(xlim=(0, 9), ylim=(0, 6.1)); ax.axis("off")
    caixa(ax, 0.0, 4.9, 2.8, 1.1, "Dados do ONS", "programação do dia D\ncortes medidos até D-2")
    caixa(ax, 3.1, 4.9, 2.8, 1.1, "Previsões do tempo", "vento e sol emitidos\nna véspera (cinco rodadas)")
    caixa(ax, 6.2, 4.9, 2.8, 1.1, "Cortes já medidos", "12 meses, hora a hora", LARANJA)
    caixa(ax, 0.9, 3.35, 4.1, 0.95, "Base por usina e hora", "só com o que se sabia na véspera")
    caixa(ax, 0.9, 1.8, 4.1, 0.95, "Geração possível", "quanto a usina geraria sem corte")
    caixa(ax, 0.0, 0.0, 2.8, 1.2, "Chance de corte", "aviso nas horas em que a\nchance chega ao limiar")
    caixa(ax, 3.1, 0.0, 2.8, 1.2, "Energia cortada", "só para detalhe:\nerro alto por usina", CINZA)
    caixa(ax, 6.2, 1.8, 2.8, 2.5, "Simulação da bateria", "carrega com energia\nque seria cortada e\nentrega quando o ONS\nlibera a usina", LARANJA)
    caixa(ax, 6.2, 0.0, 2.8, 1.2, "Estudo de bateria", "energia recuperada e\ncusto que se paga", LARANJA)
    for a, b in [((1.4, 4.9), (2.2, 4.3)), ((4.5, 4.9), (3.7, 4.3)), ((2.95, 3.35), (2.95, 2.75)), ((2.2, 1.8), (1.4, 1.2)), ((3.7, 1.8), (4.5, 1.2)),
                 ((7.6, 4.9), (7.6, 4.3)), ((7.6, 1.8), (7.6, 1.2))]:
        seta(ax, a, b)
    salvar(fig, "fluxo.png")


def linha_do_tempo() -> None:
    fig, ax = plt.subplots(figsize=(6.3, 2.5))
    ax.set(xlim=(0, 9), ylim=(0, 3.4)); ax.axis("off")
    for i, (t, cor) in enumerate((("D-2", "#eef4fc"), ("D-1 (véspera)", "#dce9fa"), ("D (dia previsto)", "#fdeee5"))):
        ax.add_patch(plt.Rectangle((3 * i, 1.25), 3, 0.6, fc=cor, ec="white", lw=2))
        ax.text(3 * i + 1.5, 1.55, t, ha="center", va="center", weight="bold")
    ax.text(1.5, 2.05, "último dia com cortes\nmedidos disponíveis", ha="center", va="bottom", fontsize=8)
    ax.text(4.1, 2.05, "previsões do tempo\nentre 5h e 19h", ha="center", va="bottom", fontsize=8)
    ax.text(5.5, 0.95, "cerca de 20h: ONS publica\na programação do dia D", ha="center", va="top", fontsize=8)
    ax.text(7.5, 2.05, "aviso para cada uma\ndas 24 horas", ha="center", va="bottom", fontsize=8)
    ax.plot([5.5, 5.5], [1.0, 1.25], color="#555555", lw=1)
    ax.plot([5.75, 5.75], [1.25, 2.75], color=LARANJA, lw=2)
    ax.text(5.75, 2.8, "momento da previsão", ha="center", va="bottom", color=TINTA, weight="bold", fontsize=8.5)
    ax.text(1.5, 0.95, "cortes de D-1 só saem\nna manhã de D: não são usados", ha="center", va="top", fontsize=8)
    salvar(fig, "linha_do_tempo.png")


def cortes_medidos() -> None:
    b = pl.scan_parquet(C.PROCESSADOS / "base.parquet").filter(E("fc").is_not_null() & (E("dia") <= date(2026, 12, 28))).select("dia", "hora", "fonte", "perda", "corte").collect()
    m = b.group_by(E("dia").dt.truncate("1mo"), "fonte").agg(E("perda").sum() / 1e6).pivot(on="fonte", index="dia", values="perda").sort("dia")
    fig, ax = plt.subplots(figsize=(6.3, 2.9))
    x = np.arange(m.height)
    ax.bar(x, m["eolica"], 0.8, color=AZUL, label="Eólica")
    ax.bar(x, m["solar"], 0.8, bottom=m["eolica"], color=LARANJA, label="Solar", ec="white", lw=0.8)
    ax.set_xticks(x[::3], [f"{d:%m/%Y}" for d in m["dia"][::3]])
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}")
    ax.set_ylabel("energia cortada (TWh)")
    ax.legend(ncols=2, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    salvar(fig, "cortes_por_mes.png")
    h = b.filter(E("dia") >= date(2025, 12, 28)).group_by("hora").agg(E("corte").mean() * 100).sort("hora")
    fig, ax = plt.subplots(figsize=(6.3, 2.7))
    ax.bar(h["hora"], h["corte"], 0.82, color=AZUL)
    ax.set_xticks(range(0, 24, 3), [f"{i}h" for i in range(0, 24, 3)])
    ax.set(ylabel="horas com corte (%)", xlabel="hora do dia (início)")
    salvar(fig, "cortes_por_hora.png")


def calibracao() -> None:
    c = av["calibracao"]
    fig, ax = plt.subplots(figsize=(4.2, 3.6))
    ax.plot([0, 100], [0, 100], "--", color=CINZA, lw=1, label="Ideal")
    ax.plot([100 * z["previsto"] for z in c], [100 * z["real"] for z in c], "o-", color=AZUL, lw=2, ms=6, label="Modelo")
    ax.set(xlabel="chance prevista (%)", ylabel="horas com corte (%)", xlim=(0, 100), ylim=(0, 100))
    ax.legend(loc="upper left")
    salvar(fig, "calibracao.png")


def gerar() -> None:
    FIGURAS.mkdir(exist_ok=True)
    fluxo()
    linha_do_tempo()
    cortes_medidos()
    calibracao()
    comp = [("Modelo", g), ("Média de\n7 dias", M7), ("Último dia\nmedido", D2), ("Programação\ndo ONS", PROG)]
    barras("comparacao.png", [r for r, _ in comp], [("Cortes avisados", [100 * m["recall"] for _, m in comp], AZUL), ("Avisos corretos", [100 * m["precisao"] for _, m in comp], LARANJA)], "%")
    casos = bat["casos"]
    pots = sorted({c["potencia_da_usina"] for c in casos})
    barras("bateria.png", [f"{100 * p:.0f}%" for p in pots], [(f"{h} horas", [100 * c["recuperacao"] for c in casos if c["horas"] == h], cor) for h, cor in ((2, AZUL), (4, LARANJA), (8, ROXO))],
           "energia recuperada (%)", x="potência da bateria, em relação à da usina")
    usadas = {b[3] for _, blocos in SECOES for b in blocos if b[0] == "figura"}
    assert usadas == {f.name for f in FIGURAS.glob("*.png")}, "figuras do texto e da pasta não batem"
