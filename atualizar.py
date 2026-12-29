"""Atualização diária em um comando: baixa o que há de novo no ONS e prevê o próximo dia programado.

Rode à noite, depois das 21h: a programação do dia seguinte costuma sair por volta das 20h.

Uso:
    python atualizar.py             # refaz o modelo sozinho se ele tiver mais de 31 dias
    python atualizar.py --treinar   # refaz o modelo agora
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys

import polars as pl

import config as C
from cortes.modelo import Previsor
from cortes.publicar import carregar, gravar_app, treinar_final

VALIDADE = 31   # dias


def etapa(*args: str) -> None:
    print("\n>", " ".join(args), flush=True)
    subprocess.run([sys.executable, *args], cwd=C.RAIZ, check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--treinar", action="store_true")
    a = ap.parse_args()
    etapa("01_obter_dados.py", "--recentes", "45")
    etapa("01b_obter_tempo.py", "--recentes", "10")
    etapa("02_preparar_dados.py")
    base = pl.read_parquet(C.PROCESSADOS / "base.parquet")
    pacote = carregar()
    idade = (base.filter(pl.col("fc").is_not_null())["dia"].max() - pacote["treinado_ate"]).days
    if a.treinar or idade > VALIDADE:
        gravar_app(base, pacote)    # antes de trocar o modelo, guarda o que o atual previu
        print(f"\nTreinando de novo: o modelo tinha {idade} dias. Leva alguns minutos.", flush=True)
        escolha = json.loads((C.MODELOS / "escolha.json").read_text(encoding="utf-8"))
        pacote = treinar_final(base, Previsor(**escolha["ajustes"]))
    dia = gravar_app(base, pacote)
    print(f"\nPronto. Previsão de {dia:%d/%m/%Y} no app." if dia else
          "\nO ONS ainda não publicou a programação do próximo dia. Rode de novo depois das 21h.")


if __name__ == "__main__":
    main()
