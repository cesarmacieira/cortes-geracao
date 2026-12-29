"""Dois modelos de árvores: chance de corte relevante e perda esperada (fração da capacidade)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import average_precision_score, roc_auc_score

from cortes.base import CATEGORIAS, ENTRADAS as BASICAS
from cortes.extras import FORMA, HISTORICO
from cortes.potencial import NOVAS

# O código da usina fica de fora: sem ele o modelo erra menos e serve para usina nova
SEM_TEMPO = [e for e in BASICAS if e != "codigo"] + HISTORICO + FORMA
ENTRADAS = SEM_TEMPO + NOVAS


def tabela(base, entradas=ENTRADAS, categorias: dict | None = None) -> pd.DataFrame:
    """Converte para pandas com as mesmas categorias do treino; usina nova vira valor ausente."""
    x = base.select(entradas).to_pandas()
    for c in x.columns:
        if c in CATEGORIAS:
            x[c] = pd.Categorical(x[c], categories=(categorias or {}).get(c) or sorted(x[c].dropna().unique()))
        else:
            x[c] = x[c].astype("float32")
    return x


class Previsor:
    """Classificador + regressor treinados com as mesmas entradas."""

    def __init__(self, entradas=ENTRADAS, erro_perda="poisson", **ajustes):
        self.entradas, self.erro_perda = list(entradas), erro_perda
        self.ajustes = {"learning_rate": 0.1, "max_iter": 150, "max_leaf_nodes": 63, "min_samples_leaf": 200,
                        "l2_regularization": 1.0, "max_features": 0.5, "early_stopping": False, "random_state": 42,
                        **ajustes}

    def treinar(self, base) -> "Previsor":
        x = tabela(base, self.entradas)
        self.categorias = {c: list(x[c].cat.categories) for c in x.columns if c in CATEGORIAS}
        self.corte = HistGradientBoostingClassifier(categorical_features="from_dtype", **self.ajustes).fit(
            x, base["corte"].to_numpy())
        self.perda = HistGradientBoostingRegressor(loss=self.erro_perda, categorical_features="from_dtype", **self.ajustes).fit(
            x, base["fc"].to_numpy())
        return self

    def prever(self, base) -> tuple[np.ndarray, np.ndarray]:
        """Chance de corte (0 a 1) e perda esperada em MW."""
        x = tabela(base, self.entradas, self.categorias)
        return self.corte.predict_proba(x)[:, 1], np.clip(self.perda.predict(x), 0, 1) * base["cap"].to_numpy()


def medir_corte(y, nota, limiar) -> dict:
    y, aviso = np.asarray(y, bool), np.asarray(nota) >= limiar
    vp, fp, fn = int((y & aviso).sum()), int((~y & aviso).sum()), int((y & ~aviso).sum())
    p, r = vp / max(vp + fp, 1), vp / max(vp + fn, 1)
    return {"ap": float(average_precision_score(y, nota)), "auc": float(roc_auc_score(y, nota)),
            "precisao": p, "recall": r, "f1": 2 * p * r / max(p + r, 1e-9), "taxa_real": float(y.mean())}


def melhor_limiar(y, nota) -> float:
    """Limiar de maior F1, em passos de 0,01."""
    return max((medir_f1(y, nota, t), t) for t in np.round(np.arange(0.05, 0.95, 0.01), 2))[1]


def medir_f1(y, nota, t) -> float:
    a = nota >= t
    return 2 * (y & a).sum() / max(y.sum() + a.sum(), 1)


def medir_energia(dia, codigo, real, previsto) -> dict:
    """Erros da energia perdida: por hora, por usina e dia, e no total do país por dia."""
    d = pd.DataFrame({"dia": dia, "codigo": codigo, "r": real, "p": previsto})
    ud, td = d.groupby(["dia", "codigo"])[["r", "p"]].sum(), d.groupby("dia")[["r", "p"]].sum()
    w = lambda t: float((t.r - t.p).abs().sum() / t.r.sum())
    return {"wape_hora": w(d), "wape_usina_dia": w(ud), "wape_pais_dia": w(td), "vies": float(d.p.sum() / d.r.sum() - 1),
            "real_gwh": float(d.r.sum() / 1e3), "previsto_gwh": float(d.p.sum() / 1e3)}
