"""ETAPA 4 - Mede no teste (agosto a dezembro de 2026) e treina o modelo publicado.

O teste imita o uso real: no começo de cada mês o modelo é refeito com o que já existia, e prevê o mês.
Ajustes e limiar vêm da etapa 3 e não mudam aqui.

Uso: python 04_avaliar.py
Saída: relatorios/avaliacao.json, modelos/previsor.joblib e dados_app/
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta

import numpy as np
import polars as pl

import config as C
from cortes.base import ATRASO, LIMIAR_CORTE
from cortes.modelo import ENTRADAS, Previsor, medir_corte, medir_energia, melhor_limiar
from cortes.nivel import nivelar
from cortes.publicar import gravar_app, gravar_teste, treinar_final

MESES = [date(2026, m, 1) for m in range(8, 13)]
AQUECIMENTO = [date(2026, 6, 1), date(2026, 7, 1)]     # só dão a partida à correção de nível; ficam fora das medidas


def referencias(d: pl.DataFrame) -> dict[str, np.ndarray]:
    """O que se consegue sem modelo, em fração da capacidade."""
    f = lambda c: d[c].fill_null(0).to_numpy()
    return {"repetir o último dia medido (D-2)": f("perda_d2"), "média dos últimos 7 dias": f("perda_m7"),
            "corte já embutido na programação do ONS": f("corte_plan_fc")}


def intervalo(d: pl.DataFrame, lim: float, n: int = 300) -> dict:
    """IC 95% por bootstrap de semanas: dias seguidos se parecem e não contam como provas separadas."""
    d = d.with_columns(aviso=pl.col("prob") >= lim, sem=pl.col("dia").dt.truncate("1w"))
    s = d.group_by("sem").agg(vp=(pl.col("aviso") & pl.col("corte")).sum(), av=pl.col("aviso").sum(),
                              re=pl.col("corte").sum(), r=pl.col("perda").sum())
    e = d.group_by("sem", "dia", "codigo").agg(x=(pl.col("perda").sum() - pl.col("previsto_mw").sum()).abs()).group_by("sem").agg(x=pl.col("x").sum())
    m = s.join(e, on="sem").select("vp", "av", "re", "r", "x").to_numpy().astype(float)
    a = np.random.default_rng(42).integers(0, len(m), (n, len(m)))
    t = m[a].sum(1)
    q = lambda v: [round(float(z), 4) for z in np.quantile(v, [0.025, 0.975])]
    return {"precisao": q(t[:, 0] / t[:, 1]), "recall": q(t[:, 0] / t[:, 2]), "wape_usina_dia": q(t[:, 4] / t[:, 3]),
            "semanas": len(m)}


def resumo(d: pl.DataFrame, lim: float) -> dict:
    return {"horas": d.height, **medir_corte(d["corte"].to_numpy(), d["prob"].to_numpy(), lim),
            **medir_energia(d["dia"].to_numpy(), d["codigo"].to_numpy(), d["perda"].to_numpy(), d["previsto_mw"].to_numpy())}


def main() -> None:
    escolha = json.loads((C.MODELOS / "escolha.json").read_text(encoding="utf-8"))
    lim, ajustes = escolha["limiar"], escolha["ajustes"]
    assert escolha["nivel"], "a etapa 3 dispensou a correção de nível: retire-a também de cortes/publicar.py"
    tudo = pl.read_parquet(C.PROCESSADOS / "base.parquet")
    base = tudo.filter(pl.col("fc").is_not_null())
    marca = hashlib.sha1(json.dumps([ajustes, ENTRADAS]).encode()).hexdigest()[:8]
    partes = []
    for ini in AQUECIMENTO + MESES:
        fim = (ini + timedelta(days=32)).replace(day=1)
        teste = base.filter((pl.col("dia") >= ini) & (pl.col("dia") < fim))
        treino = base.filter(pl.col("dia") <= ini - timedelta(days=ATRASO))
        # Cada mês pronto fica guardado: se o computador desligar, a próxima execução continua dali
        ponto = C.PROCESSADOS / "avaliacao" / f"{ini:%Y_%m}_{marca}_{treino.height}_{teste.height}.npz"
        if ponto.exists():
            prob, mw = (np.load(ponto)[k] for k in ("prob", "mw"))
        else:
            prob, mw = Previsor(**ajustes).treinar(treino).prever(teste)
            ponto.parent.mkdir(exist_ok=True)
            np.savez(ponto.with_suffix(".tmp.npz"), prob=prob, mw=mw)
            ponto.with_suffix(".tmp.npz").replace(ponto)
        partes.append(teste.with_columns(prob=pl.Series(prob), previsto_base=pl.Series(mw)))
        print(ini, "pronto", flush=True)
    todo = nivelar(pl.concat(partes))
    t = todo.filter(pl.col("dia") >= MESES[0])
    partes = [t.filter(pl.col("dia").dt.truncate("1mo") == m) for m in MESES]

    val = base.filter(pl.col("dia").is_between(date(2026, 4, 1), date(2026, 7, 31)))
    refs = {}
    for (nome, v), (_, r) in zip(referencias(val).items(), referencias(t).items()):
        l = melhor_limiar(val["corte"].to_numpy(), v)   # cada referência também ganha o melhor limiar da validação
        refs[nome] = {**medir_corte(t["corte"].to_numpy(), r, l),
                      **medir_energia(t["dia"].to_numpy(), t["codigo"].to_numpy(), t["perda"].to_numpy(), r * t["cap"].to_numpy())}
    dados = json.loads((C.RELATORIOS / "dados.json").read_text(encoding="utf-8"))
    tarde = [date.fromisoformat(x) for x in dados["dias_publicados_depois"]]
    faixa = t.with_columns(f=(pl.col("prob") * 10).floor().clip(0, 9)).group_by("f").agg(
        previsto=pl.col("prob").mean(), real=pl.col("corte").mean(), horas=pl.len()).sort("f")
    ud = t.group_by("dia", "codigo", "fonte").agg(pl.col("perda", "previsto_mw", "cap").sum())
    av = {"limiar": lim, "teste_inicio": str(t["dia"].min()), "teste_fim": str(t["dia"].max()),
          "dias": t["dia"].n_unique(), "usinas": t["codigo"].n_unique(), "geral": resumo(t, lim), "ic95": intervalo(t, lim),
          "referencias": refs,
          "por_fonte": {f: resumo(t.filter(pl.col("fonte") == f), lim) for f in ("eolica", "solar")},
          "por_mes": {str(m)[:7]: resumo(p, lim) for m, p in zip(MESES, partes)},
          "so_dias_publicados_na_vespera": resumo(t.filter(~pl.col("dia").is_in(tarde)), lim),
          "dias_publicados_depois_no_teste": t.filter(pl.col("dia").is_in(tarde))["dia"].n_unique(),
          "calibracao": faixa.to_dicts(),
          "por_limiar": [{"limiar": x, **{k: round(v, 4) for k, v in medir_corte(t["corte"].to_numpy(), t["prob"].to_numpy(), x).items()
                                          if k in ("precisao", "recall", "f1")}} for x in sorted({lim, *np.round(np.arange(0.1, 0.91, 0.1), 2).tolist()})],
          "correlacao_usina_dia": float(np.corrcoef(ud["perda"], ud["previsto_mw"])[0, 1])}
    (C.RELATORIOS / "avaliacao.json").write_text(json.dumps(av, indent=1, ensure_ascii=False), encoding="utf-8")

    # Modelo publicado: mesmos ajustes, com todos os dias medidos
    gravar_teste(t)
    gravar_app(tudo, treinar_final(tudo, Previsor(**ajustes)))
    print(json.dumps({k: av[k] for k in ("geral", "ic95", "referencias", "por_fonte", "so_dias_publicados_na_vespera")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
