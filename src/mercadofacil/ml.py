"""Estagio ml: classificacao de conversao com DecisionTreeClassifier deterministico."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from mercadofacil.io_utils import escrever_json

# Ordem exata exigida pelo contrato (event_type_idx e excluida por data leakage).
COLUNAS_FEATURES: list[str] = ["price", "price_ratio", "user_bucket"]
COLUNA_ALVO: str = "converteu"


def treinar_e_avaliar(caminho_features: Path) -> float:
    """Treina DecisionTreeClassifier(random_state=42) e retorna acuracia com 4 casas."""
    df = pd.read_parquet(caminho_features)
    x_dados = df[COLUNAS_FEATURES]
    y_alvo = df[COLUNA_ALVO]

    x_treino, x_teste, y_treino, y_teste = train_test_split(
        x_dados,
        y_alvo,
        test_size=0.3,
        random_state=42,
        shuffle=True,
    )

    modelo = DecisionTreeClassifier(random_state=42)
    modelo.fit(x_treino, y_treino)
    predicoes = modelo.predict(x_teste)
    acuracia = float(accuracy_score(y_teste, predicoes))
    return round(acuracia, 4)


def executar(entrada: Path, saida: Path) -> None:
    """Executa o estagio ml lendo features.parquet e gravando ml_metrics.json."""
    acuracia = treinar_e_avaliar(entrada)
    escrever_json(saida, {"accuracy": acuracia})
