"""Estágio ml: árvore de decisão que prevê se um evento é compra (converteu).

Configuração fixada pelo enunciado para o resultado ser reproduzível.
`event_type_idx` fica de fora de propósito: ele codifica o próprio rótulo
(vazamento de alvo); ver docs/analise.md.
"""
import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

FEATURES = ["price", "price_ratio", "user_bucket"]
ROTULO = "converteu"


def acuracia(dados: pd.DataFrame) -> float:
    X, y = dados[FEATURES], dados[ROTULO]
    X_treino, X_teste, y_treino, y_teste = train_test_split(
        X, y, test_size=0.3, random_state=42, shuffle=True)
    modelo = DecisionTreeClassifier(random_state=42).fit(X_treino, y_treino)
    return round(accuracy_score(y_teste, modelo.predict(X_teste)), 4)


def executar(entrada: Path, saida: Path) -> None:
    resultado = {"accuracy": acuracia(pd.read_parquet(entrada))}
    saida.write_text(json.dumps(resultado, sort_keys=True) + "\n", encoding="utf-8")
