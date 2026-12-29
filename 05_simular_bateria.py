"""ETAPA 5 - Simula baterias de vários tamanhos em todas as usinas, com os cortes medidos em 12 meses.

Uso: python 05_simular_bateria.py
Saída: relatorios/bateria.json
"""
import json

import pandas as pd

import config as C
from cortes.bateria import simular

PARTES, HORAS, EFICIENCIA = (0.1, 0.2, 0.5), (2, 4, 8), 0.85


def main() -> None:
    h = pd.read_parquet(C.DADOS_APP / "historico.parquet")
    casos = [(p, d) for p in PARTES for d in HORAS]
    total, entregue, usinas = 0.0, [0.0] * len(casos), 0
    for _, x in h.groupby("codigo"):
        x = x.set_index(pd.to_datetime(x["dia"]) + pd.to_timedelta(x["hora"], unit="h")).asfreq("h")
        falta = x["geracao"].isna()
        x["limitada"] = falta | x["limitada"].eq(True)
        cap = x["geracao"].max()
        if not x["perda"].sum() > 0 or not cap > 0:
            continue
        r = simular(x["perda"], x["geracao"], cap, x["limitada"], [p * cap for p, _ in casos], [d for _, d in casos], EFICIENCIA)
        total, usinas = total + r["cortada_mwh"], usinas + 1
        entregue = [a + b for a, b in zip(entregue, r["entregue_mwh"])]
    rel = {"inicio": str(h["dia"].min())[:10], "fim": str(h["dia"].max())[:10], "usinas": usinas, "cortada_twh": round(total / 1e6, 2),
           "eficiencia": EFICIENCIA, "casos": [{"potencia_da_usina": p, "horas": d, "entregue_twh": round(float(e) / 1e6, 2),
                                                "recuperacao": round(float(e) / total, 4)} for (p, d), e in zip(casos, entregue)]}
    (C.RELATORIOS / "bateria.json").write_text(json.dumps(rel, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rel, ensure_ascii=False))


if __name__ == "__main__":
    main()
