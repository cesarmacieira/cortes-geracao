"""ETAPA 3 - Escolhe entradas, ajustes e limiar de aviso na validação. Não olha o teste.

  validação  dezembro de 2025, janeiro a março e abril a julho de 2026: em cada período o modelo só conhece o passado
  teste      agosto de 2026 em diante (etapa 4)

Uso: python 03_treinar.py     Continua de onde parou: cada período pronto fica em data/processados/validacao.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta

import numpy as np
import polars as pl

import config as C
from cortes.base import ATRASO
from cortes.modelo import ENTRADAS, Previsor, medir_corte, medir_energia, melhor_limiar
from cortes.nivel import nivelar

AJUSTES = {"learning_rate": 0.04, "max_iter": 400, "min_samples_leaf": 400, "max_leaf_nodes": 127, "max_features": 0.3}
PERIODOS = [(date(2025, 12, 1), date(2025, 12, 31)), (date(2026, 1, 1), date(2026, 3, 31)), (date(2026, 4, 1), date(2026, 7, 31))]
# "nivel" liga a correção pelos erros recentes já medidos (cortes/nivel.py)
CANDIDATOS = {
    "cinco previsões do tempo, sem correção de nível": {**AJUSTES},
    "cinco previsões do tempo e correção de nível": {"nivel": True, **AJUSTES},
}


def escolher(res: dict) -> str:
    """Menor erro de energia por usina e dia, entre os que quase empatam no AP e têm viés de até 10%."""
    topo = max(r["ap"] for r in res.values())
    bons = [n for n, r in res.items() if r["ap"] >= topo - 0.005 and abs(r["vies"]) <= 0.10]
    return min(bons or res, key=lambda n: res[n]["wape_usina_dia"])


def prever(base: pl.DataFrame, ini: date, fim: date, ajustes: dict) -> tuple:
    treino, val = base.filter(pl.col("dia") <= ini - timedelta(days=ATRASO + 1)), base.filter(pl.col("dia").is_between(ini, fim))
    marca = hashlib.sha1(json.dumps([ajustes, ENTRADAS]).encode()).hexdigest()[:8]
    ponto = C.PROCESSADOS / "validacao" / f"{ini:%Y_%m}_{marca}_{treino.height}_{val.height}.npz"
    if not ponto.exists():
        prob, mw = Previsor(**ajustes).treinar(treino).prever(val)
        ponto.parent.mkdir(exist_ok=True)
        np.savez(ponto.with_suffix(".tmp.npz"), prob=prob, mw=mw)
        ponto.with_suffix(".tmp.npz").replace(ponto)
    z = np.load(ponto)
    print(ini, "pronto", flush=True)
    return val.with_columns(prob=pl.Series(z["prob"]), previsto_base=pl.Series(z["mw"])), treino.height


def medidas(d: pl.DataFrame, coluna: str, lim: float) -> dict:
    y, prob = d["corte"].to_numpy(), d["prob"].to_numpy()
    return {**medir_corte(y, prob, lim), **medir_energia(d["dia"].to_numpy(), d["codigo"].to_numpy(), d["perda"].to_numpy(), d[coluna].to_numpy()),
            "brier": float(np.mean((prob - y) ** 2))}


def main() -> None:
    base = pl.read_parquet(C.PROCESSADOS / "base.parquet").filter(pl.col("fc").is_not_null())
    res, feitos = {}, {}
    for nome, aj in CANDIDATOS.items():
        nivel, aj = aj.get("nivel", False), {k: v for k, v in aj.items() if k != "nivel"}
        chave = str(aj)
        if chave not in feitos:
            partes = [prever(base, ini, fim, aj) for ini, fim in PERIODOS]
            feitos[chave] = nivelar(pl.concat([p for p, _ in partes])), [n for _, n in partes]
        d, linhas = feitos[chave]
        coluna = "previsto_mw" if nivel else "previsto_base"
        lim = melhor_limiar(d["corte"].to_numpy(), d["prob"].to_numpy())
        res[nome] = {"limiar": float(lim), **medidas(d, coluna, lim),
                     "por_periodo": {f"{i} a {f}": medidas(d.filter(pl.col("dia").is_between(i, f)), coluna, lim) for i, f in PERIODOS}}
        print(nome, {k: round(v, 3) for k, v in res[nome].items() if k != "por_periodo"}, flush=True)
    vence = escolher(res)
    C.MODELOS.mkdir(exist_ok=True)
    (C.RELATORIOS / "validacao.json").write_text(json.dumps({"vencedor": vence, "treino_linhas": linhas, "validacao_linhas": d.height, "candidatos": res},
                                                            indent=1, ensure_ascii=False), encoding="utf-8")
    (C.MODELOS / "escolha.json").write_text(json.dumps(
        {"nome": vence, "nivel": CANDIDATOS[vence].get("nivel", False), "ajustes": {k: v for k, v in CANDIDATOS[vence].items() if k != "nivel"},
         "limiar": res[vence]["limiar"]}, indent=1, ensure_ascii=False), encoding="utf-8")
    print("Vencedor:", vence)


if __name__ == "__main__":
    main()
