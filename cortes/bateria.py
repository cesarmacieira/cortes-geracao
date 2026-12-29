"""Simula uma bateria instalada na usina, carregada só com a energia que seria cortada."""
from __future__ import annotations

import numpy as np


def simular(perda, geracao, limite, bloqueada, potencia, horas, eficiencia=0.85) -> dict:
    """Simulação hora a hora, com valores em MW (igual a MWh, porque o passo é de uma hora).

    perda      energia cortada em cada hora
    geracao    geração entregue em cada hora
    limite     maior injeção já observada, usada como limite da conexão
    bloqueada  True quando o ONS limitou a usina na hora: a bateria não descarrega
    potencia, horas  número ou vetor, para simular vários tamanhos de uma vez
    eficiencia ida e volta; a perda é cobrada na carga
    """
    potencia, horas = np.broadcast_arrays(np.atleast_1d(np.asarray(potencia, float)), np.atleast_1d(np.asarray(horas, float)))
    energia = potencia * horas
    perda, geracao = np.nan_to_num(np.asarray(perda, float)), np.nan_to_num(np.asarray(geracao, float))
    espaco = np.clip(np.asarray(limite, float) - geracao, 0, None) * ~np.asarray(bloqueada, bool)
    n, k = len(perda), len(potencia)
    carga, entrega, nivel = np.zeros((n, k)), np.zeros((n, k)), np.zeros((n, k))
    soc = np.zeros(k)
    for t in range(n):
        if perda[t] > 0:
            carga[t] = np.minimum(np.minimum(potencia, perda[t]), (energia - soc) / eficiencia)
            soc = soc + carga[t] * eficiencia
        elif espaco[t] > 0:
            entrega[t] = np.minimum(np.minimum(potencia, espaco[t]), soc)
            soc = soc - entrega[t]
        nivel[t] = soc
    total = perda.sum()
    return {"carga": carga, "entrega": entrega, "nivel": nivel, "cortada_mwh": float(total),
            "entregue_mwh": entrega.sum(0), "recuperacao": entrega.sum(0) / total if total else np.zeros(k),
            "ciclos": entrega.sum(0) / np.where(energia > 0, energia, np.nan)}


def investimento_maximo(mwh_ano, preco, energia_mwh, anos, juros=0.0) -> float:
    """Maior custo por kWh instalado que se paga no prazo, em R$/kWh, sem perda de capacidade com o uso."""
    fator = anos if juros == 0 else (1 - (1 + juros) ** -anos) / juros
    return max(0.0, mwh_ano * preco * fator / energia_mwh / 1000)
