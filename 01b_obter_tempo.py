"""ETAPA 1b - Baixa as previsões do tempo emitidas na véspera (GFS e IFS), só no recorte do Brasil.

Uso: python 01b_obter_tempo.py [--recentes DIAS] [--modelo ifs|ifs12|gfs]     Pode ser interrompido: continua de onde parou.
"""
from __future__ import annotations

import argparse
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta

import config as C
from cortes.tempo import MODELOS, baixar_dia


def main(recentes: int | None = None, modelos=tuple(MODELOS), paralelos: int = 12) -> None:
    fim = date.today() + timedelta(days=1)
    ini = fim - timedelta(days=recentes) if recentes else date.fromisoformat(C.INICIO) + timedelta(days=2)
    dias = [fim - timedelta(days=i) for i in range((fim - ini).days + 1)]
    for m in modelos:
        t, conta, faltas = time.time(), {}, []
        with ThreadPoolExecutor(paralelos) as ex:
            fut = {ex.submit(baixar_dia, m, d): d for d in dias}
            for k, f in enumerate(as_completed(fut), 1):
                try:
                    r = f.result()
                except ConnectionError as e:
                    r = f"falha: {e}"
                conta[r.split(":")[0]] = conta.get(r.split(":")[0], 0) + 1
                if r not in ("ok", "baixado"):
                    faltas.append(str(fut[f]))
                if k % 50 == 0:
                    print(m, k, "de", len(dias), conta, round(time.time() - t), "s", flush=True)
        print(m, conta, "sem previsão:", sorted(faltas), flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--recentes", type=int)
    a.add_argument("--modelo", choices=[*MODELOS])
    a = a.parse_args()
    main(a.recentes, (a.modelo,) if a.modelo else tuple(MODELOS))
