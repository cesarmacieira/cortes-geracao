"""ETAPA 2 - Monta a base horária por usina, só com o que era conhecido na véspera.

Momento da previsão: noite do dia D-1, depois que o ONS publica a programação do dia D.
  - Programação e previsão do dia D: disponíveis, e também a previsão do tempo emitida em D-1.
  - Cortes medidos: disponíveis até D-2, porque o ONS publica cada dia na manhã seguinte.

Uso: python 02_preparar_dados.py
Saída: data/processados/base.parquet, usinas.parquet, cmo.parquet e relatorios/dados.json
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import polars as pl

import config as C
from cortes import potencial
from cortes.base import atributos, casar_codigos
from cortes.extras import adicionar
from cortes.leitura import dia_do_arquivo, folga_publicacao


def ler_cortes() -> pl.DataFrame:
    partes = []
    for fonte in ("eolica", "solar"):
        for f in sorted((C.BRUTOS / fonte).glob("*.parquet")):
            partes.append(pl.read_parquet(f, columns=[
                "id_ons", "id_pontoconexao", "nom_usina", "id_subsistema", "id_estado", "nom_agenteoperador", "din_instante",
                "val_geracao", "val_disponibilidade", "val_geracaolimitada", "cod_razaorestricao",
                "val_geracaonaorealizadaapurada", "val_geracaonaorealizadaapuradafinal"])
                .with_columns(pl.col(pl.String).str.strip_chars(), fonte=pl.lit(fonte)))
    return pl.concat(partes, how="vertical_relaxed").with_columns(
        codigo=pl.col("id_ons").str.replace("^CJU_", ""), dia=pl.col("din_instante").dt.date(),
        hora=pl.col("din_instante").dt.hour().cast(pl.Int8),
        perda=pl.coalesce("val_geracaonaorealizadaapuradafinal", pl.lit(0.0)),
        perda_apurada=pl.coalesce("val_geracaonaorealizadaapurada", pl.lit(0.0)))


def ler_programacao(f) -> tuple[pl.DataFrame, pl.DataFrame]:
    d = pl.read_parquet(f, columns=["num_patamar", "cod_exibicaousina", "nom_usina",
                                    "tip_geracao", "id_subsistema", "val_geracaoprogramada"]).with_columns(
        pl.col(pl.String).str.strip_chars()).with_columns(pl.col("val_geracaoprogramada").cast(pl.Float64),
        dia=pl.lit(dia_do_arquivo(f.name)), patamar=pl.col("num_patamar").cast(pl.Int16) - 1)
    classe = (pl.when(pl.col("nom_usina").str.starts_with("MMGD")).then(pl.lit("mmgd"))
              .when(pl.col("tip_geracao") == "EÓLICA").then(pl.lit("eolica"))
              .when(pl.col("tip_geracao") == "SOLAR").then(pl.lit("solar"))
              .when(pl.col("tip_geracao") == "HIDRÁULICA").then(pl.lit("hidro")).otherwise(pl.lit("termica")))
    d = d.with_columns(classe=classe)
    sistema = d.group_by("dia", "patamar", "id_subsistema", "classe").agg(mw=pl.col("val_geracaoprogramada").sum())
    usinas = d.filter(pl.col("classe").is_in(["eolica", "solar"])).select(
        "dia", "patamar", codigo="cod_exibicaousina", programado="val_geracaoprogramada")
    return sistema, usinas


def ler_previsao(f) -> pl.DataFrame:
    return pl.read_parquet(f).select(
        dia=pl.lit(dia_do_arquivo(f.name)), patamar=pl.col("num_patamar").cast(pl.Int16) - 1, pdp=pl.col("cod_usinapdp").str.strip_chars(),
        previsto=pl.col("val_previsao").cast(pl.Float64), programado_pdp=pl.col("val_programado").cast(pl.Float64))


def ler_locais(usinas: pl.DataFrame) -> pl.DataFrame:
    """Latitude e longitude da subestação coletora (ou do ponto de conexão, quando ela falta)."""
    c = ["id_ons", "din_instante", "val_latitudesecoletora", "val_longitudesecoletora", "val_latitudepontoconexao", "val_longitudepontoconexao"]
    d = pl.concat([pl.scan_parquet(f).select(c).group_by("id_ons").agg(pl.all().last()).collect()
                   for f in sorted((C.BRUTOS / "local").glob("*.parquet"))], how="vertical_relaxed")
    d = d.with_columns(lat=pl.coalesce(c[2], c[4]), lon=pl.coalesce(c[3], c[5])).drop_nulls(["lat", "lon"])
    return usinas.join(d.sort("din_instante").group_by("id_ons").agg(pl.col("lat", "lon").last()), on="id_ons").select("codigo", "lat", "lon")


def main() -> None:
    C.PROCESSADOS.mkdir(parents=True, exist_ok=True)
    C.RELATORIOS.mkdir(exist_ok=True)
    with ThreadPoolExecutor(6) as ex:
        prog = list(ex.map(ler_programacao, sorted((C.BRUTOS / "programacao").glob("*.parquet"))))
        prev = pl.concat(ex.map(ler_previsao, sorted((C.BRUTOS / "previsao").glob("*.parquet"))))
    sistema, prog_usina = pl.concat([p[0] for p in prog]), pl.concat([p[1] for p in prog])
    cortes = ler_cortes()
    assert not cortes.select(pl.struct("id_ons", "din_instante").is_duplicated().any()).item()
    alvo = cortes["codigo"].unique().to_list()
    prog_usina = prog_usina.filter(pl.col("codigo").is_in(alvo))
    mapa = casar_codigos(prog_usina, prev)
    base, usinas = atributos(cortes, sistema, prog_usina, prev, mapa)
    ponto = cortes.sort("din_instante").group_by("codigo").agg(ponto=pl.col("id_pontoconexao").last())
    locais = ler_locais(usinas)
    base = potencial.adicionar(adicionar(base, ponto), locais)
    base.write_parquet(C.PROCESSADOS / "base.parquet")
    usinas.join(locais, on="codigo", how="left").write_parquet(C.PROCESSADOS / "usinas.parquet")
    pl.concat([pl.read_parquet(f, columns=["id_subsistema", "din_instante", "val_cmo"]).with_columns(
        pl.col("id_subsistema").str.strip_chars(), pl.col("val_cmo").cast(pl.Float64),
        pl.col("din_instante").cast(pl.Datetime("us")))
        for f in sorted((C.BRUTOS / "cmo").glob("*.parquet"))]).group_by(
        "id_subsistema", dia=pl.col("din_instante").dt.date(), hora=pl.col("din_instante").dt.hour().cast(pl.Int8)
    ).agg(cmo=pl.col("val_cmo").mean()).sort("id_subsistema", "dia", "hora").write_parquet(C.PROCESSADOS / "cmo.parquet")

    # Prova de que a entrada existia na véspera: data de publicação no servidor do ONS
    man = json.loads((C.BRUTOS / "manifesto.json").read_text(encoding="utf-8"))
    folga, atrasados = [], set()
    for k, v in man.items():
        if k.startswith(("previsao/", "programacao/")):
            folga.append(folga_publicacao(k, v))
            if folga[-1] <= 0:
                atrasados.add(str(dia_do_arquivo(k)))
    rel = {"linhas": base.height, "usinas": base["codigo"].n_unique(),
           "dias": base["dia"].n_unique(), "linhas_a_prever": base["fc"].null_count(), "inicio": str(base["dia"].min()), "fim": str(base["dia"].max()),
           "usinas_com_previsao_ons": mapa["codigo"].n_unique(),
           "usinas_com_localizacao": locais.height, "linhas_sem_previsao_tempo": round(base["vento_ifs12"].is_null().mean(), 4),
           "linhas_sem_previsao_ons": round(base["previsto"].is_null().mean(), 4),
           "horas_com_corte": round(base["corte"].mean(), 4),
           "perda_total_twh": round(base["perda"].sum() / 1e6, 2),
           "perda_nov_2026_twh": round(cortes.filter(pl.col("dia").dt.strftime("%Y-%m") == "2026-11")["perda"].sum() / 2e6, 3),
           "publicacao_antes_do_dia": round(float(np.mean(np.array(folga) > 0)), 4),
           "publicacao_folga_horas_mediana": round(float(np.median(folga)), 1),
           "dias_publicados_depois": sorted(atrasados)}
    (C.RELATORIOS / "dados.json").write_text(json.dumps(rel, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rel, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
