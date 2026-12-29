"""Base horária por usina. Toda entrada respeita o que era conhecido na noite da véspera."""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import polars as pl

ATRASO = 2              # último dia de cortes medidos disponível na véspera: D-2
LIMIAR_CORTE = 0.05     # hora com corte relevante: perda média de pelo menos 5% da capacidade
CATEGORIAS = ["codigo", "id_estado", "id_subsistema", "fonte"]
FERIADOS = {date(a, m, d) for a in range(2024, 2028) for m, d in
            [(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25)]} | {
    # Carnaval, Sexta-feira Santa e Corpus Christi
    *(date(2025, m, d) for m, d in [(3, 3), (3, 4), (4, 18), (6, 19)]),
    *(date(2026, m, d) for m, d in [(2, 16), (2, 17), (4, 3), (6, 4)]),
    *(date(2027, m, d) for m, d in [(2, 8), (2, 9), (3, 26), (5, 27)])}


def casar_codigos(prog: pl.DataFrame, prev: pl.DataFrame, minimo: float = 0.98) -> pl.DataFrame:
    """Liga o código da usina no ONS ao código no PDP, que não têm chave comum publicada.

    As duas bases trazem a mesma geração programada. Em cada trimestre, um par só vale se as séries forem
    iguais em 98% dos patamares não nulos e nenhum outro código chegar perto.
    """
    tri = pl.col("dia").dt.year() * 10 + pl.col("dia").dt.quarter()
    saida = []
    for t in sorted(prog.select(tri.unique()).to_series()):
        a = prog.filter(tri == t).pivot(on="codigo", index=["dia", "patamar"], values="programado", aggregate_function="first")
        b = prev.filter(tri == t).pivot(on="pdp", index=["dia", "patamar"], values="programado_pdp", aggregate_function="first")
        ab = a.select("dia", "patamar").join(b.select("dia", "patamar"), on=["dia", "patamar"]).sort("dia", "patamar")
        a, b = (ab.join(x, on=["dia", "patamar"], how="left", maintain_order="left").drop("dia", "patamar") for x in (a, b))
        ma, mb = a.to_numpy().astype("float32"), b.to_numpy().astype("float32")
        for i, cod in enumerate(a.columns):
            x = ma[:, [i]]
            vale = ~np.isnan(x) & ~np.isnan(mb) & ((x > 0) | (mb > 0))
            n = vale.sum(0)
            nota = np.where(n >= 48, ((x == mb) & vale).sum(0) / np.maximum(n, 1), 0)
            ordem = np.argsort(nota)[::-1]
            if nota[ordem[0]] >= minimo and nota[ordem[1]] < 0.9:
                saida.append((t, cod, b.columns[ordem[0]], float(nota[ordem[0]])))
    return pl.DataFrame(saida, schema=["tri", "codigo", "pdp", "nota"], orient="row")


def atributos(cortes, sistema, prog_usina, prev, mapa) -> tuple[pl.DataFrame, pl.DataFrame]:
    hora = (pl.col("patamar") // 2).cast(pl.Int8).alias("hora")
    chave = ["codigo", "dia", "hora"]

    # 1. Alvo e medidas por hora
    h = cortes.group_by(chave).agg(
        pl.col("fonte", "id_estado", "id_subsistema").last(), pl.col("val_geracao").mean().alias("geracao"),
        pl.col("val_disponibilidade").mean().alias("disponibilidade"), pl.col("perda").mean(),
        pl.col("perda_apurada").mean(), pl.col("val_geracaolimitada").is_not_null().mean().alias("limitada"),
        (pl.col("cod_razaorestricao") == "ENE").fill_null(False).mean().alias("ene"))
    # Dias já programados e ainda sem medição: linhas vazias, para o modelo prever
    ultimo = h["dia"].max()
    futuros = prog_usina.filter(pl.col("dia") > ultimo).select("codigo", "dia", hora).unique()
    fixos = h.filter(pl.col("dia") == ultimo).select("codigo", "fonte", "id_estado", "id_subsistema").unique()
    h = pl.concat([h, futuros.join(fixos, on="codigo")], how="diagonal_relaxed")
    # Capacidade conhecida na véspera: maior disponibilidade ou geração dos 60 dias até D-2
    dia = h.filter(pl.col("dia") <= ultimo).group_by("codigo", "dia").agg(m=pl.max_horizontal(pl.col("disponibilidade").max(), pl.col("geracao").max())).sort("codigo", "dia")
    dia = dia.rolling("dia", period="60d", group_by="codigo").agg(cap=pl.col("m").max()).with_columns(
        dia=pl.col("dia") + timedelta(days=ATRASO))
    h = h.join(dia, on=["codigo", "dia"], how="inner").filter(pl.col("cap") >= 5).with_columns(
        fc=pl.col("perda") / pl.col("cap"))

    # 2. Histórico da usina, na mesma hora, até D-2
    s = h.filter(pl.col("dia") <= ultimo).select(*chave, "fc", "limitada", "ene")
    for n in (2, 3, 7):
        h = h.join(s.select("codigo", pl.col("dia") + timedelta(days=n), "hora", pl.col("fc").alias(f"perda_d{n}")),
                   on=chave, how="left")
    for janela in (7, 28):
        r = s.sort("codigo", "hora", "dia").rolling("dia", period=f"{janela}d", group_by=["codigo", "hora"]).agg(
            pl.col("fc").mean().alias(f"perda_m{janela}"), pl.col("limitada").mean().alias(f"limitada_m{janela}"),
            pl.col("ene").mean().alias(f"ene_m{janela}")).with_columns(dia=pl.col("dia") + timedelta(days=ATRASO))
        h = h.join(r, on=chave, how="left")
    # Corte recente dos vizinhos: estado e subsistema, mesma fonte
    for nivel in ("id_estado", "id_subsistema"):
        g = h.filter(pl.col("dia") <= ultimo).group_by(nivel, "fonte", "dia", "hora").agg((pl.col("perda").sum() / pl.col("cap").sum()).alias(f"perda_{nivel}_d2"))
        h = h.join(g.with_columns(dia=pl.col("dia") + timedelta(days=ATRASO)), on=[nivel, "fonte", "dia", "hora"], how="left")

    # 3. Programação do dia D para a usina
    pu = prog_usina.group_by("codigo", "dia", hora).agg(pl.col("programado").mean())
    pv = prev.group_by("pdp", "dia", hora).agg(pl.col("previsto").mean()).with_columns(
        tri=pl.col("dia").dt.year() * 10 + pl.col("dia").dt.quarter()).join(
        mapa.select("codigo", "pdp", "tri"), on=["pdp", "tri"]).select("codigo", "dia", "hora", "previsto")
    h = h.join(pu, on=chave, how="left").join(pv, on=chave, how="left").with_columns(
        corte_plan=(pl.col("previsto") - pl.col("programado")).clip(0)).with_columns(
        prev_fc=pl.col("previsto") / pl.col("cap"), prog_fc=pl.col("programado") / pl.col("cap"),
        corte_plan_fc=pl.col("corte_plan") / pl.col("cap"))
    for nivel in ("id_estado", "id_subsistema"):
        g = h.group_by(nivel, "dia", "hora").agg(
            (pl.col("corte_plan").sum() / pl.col("cap").sum()).alias(f"corte_plan_{nivel}"),
            (pl.col("previsto").sum() / pl.col("cap").sum()).alias(f"prev_{nivel}"))
        h = h.join(g, on=[nivel, "dia", "hora"], how="left")

    # 4. Situação do sistema no dia D: soma programada ~ carga, e o que sobra depois da solar distribuída
    sh = sistema.with_columns(pl.col("id_subsistema").str.strip_chars()).group_by(
        "dia", hora, "id_subsistema", "classe").agg(pl.col("mw").sum() / 2)
    sin = sh.group_by("dia", "hora").agg(
        carga=pl.col("mw").sum(), **{f"sin_{c}": pl.col("mw").filter(pl.col("classe") == c).sum()
                                     for c in ("eolica", "solar", "mmgd", "hidro", "termica")},
        ne_renovavel=pl.col("mw").filter((pl.col("id_subsistema") == "NE") & pl.col("classe").is_in(["eolica", "solar"])).sum(),
        ne_hidro=pl.col("mw").filter((pl.col("id_subsistema") == "NE") & (pl.col("classe") == "hidro")).sum(),
        n_hidro=pl.col("mw").filter((pl.col("id_subsistema") == "N") & (pl.col("classe") == "hidro")).sum())
    tot = h.group_by("dia", "hora").agg(sin_prev=pl.col("previsto").sum(), sin_corte_plan=pl.col("corte_plan").sum())
    sin = sin.join(tot, on=["dia", "hora"]).with_columns(liquida=pl.col("carga") - pl.col("sin_mmgd")).with_columns(
        folga=pl.col("liquida") - pl.col("sin_prev"), part_renovavel=pl.col("sin_prev") / pl.col("liquida"))
    sin = sin.with_columns(folga_min_dia=pl.col("folga").min().over("dia"),
                           corte_plan_dia=pl.col("sin_corte_plan").mean().over("dia"))
    h = h.join(sin, on=["dia", "hora"], how="inner")

    h = h.with_columns(corte=pl.col("fc") >= LIMIAR_CORTE, dia_semana=pl.col("dia").dt.weekday(),
                       feriado=pl.col("dia").is_in(list(FERIADOS)))
    usinas = cortes.sort("din_instante").group_by("codigo").agg(
        pl.col("nom_usina", "id_ons", "fonte", "id_estado", "id_subsistema", "nom_agenteoperador").last()).sort("nom_usina")
    return h.sort("dia", "hora", "codigo"), usinas


ENTRADAS = [*CATEGORIAS, "hora", "dia_semana", "feriado", "cap",
            "prev_fc", "prog_fc", "corte_plan_fc", "corte_plan_id_estado", "corte_plan_id_subsistema",
            "prev_id_estado", "prev_id_subsistema",
            "perda_d2", "perda_d3", "perda_d7", "perda_m7", "perda_m28", "limitada_m7", "limitada_m28", "ene_m7", "ene_m28",
            "perda_id_estado_d2", "perda_id_subsistema_d2",
            "carga", "liquida", "folga", "part_renovavel", "folga_min_dia", "sin_corte_plan", "corte_plan_dia",
            "sin_prev", "sin_mmgd", "sin_hidro", "sin_termica", "ne_renovavel", "ne_hidro", "n_hidro"]
