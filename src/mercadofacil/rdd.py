"""Estagio rdd: receita por usuario usando exclusivamente a API PySpark RDD."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from pyspark.sql import SparkSession

from mercadofacil.io_utils import escrever_csv
from mercadofacil.spark_utils import criar_sessao_spark


def executar(
    entrada: Path,
    saida: Path,
    spark: SparkSession | None = None,
) -> None:
    """Calcula receita de compras por user_id via Spark RDD e grava revenue_by_user.csv."""
    sessao_propria = spark is None
    sessao = spark or criar_sessao_spark("mercadofacil-rdd")

    try:
        sc = sessao.sparkContext
        rdd_bruto = sc.textFile(str(entrada))
        rdd_receita = (
            rdd_bruto.filter(lambda linha: bool(linha.strip()))
            .map(json.loads)
            .filter(lambda evento: evento.get("event_type") == "purchase")
            .map(lambda evento: (int(evento["user_id"]), Decimal(str(evento["price"]))))
            .reduceByKey(lambda a, b: a + b)
            .sortByKey(ascending=True)
        )
        pares = rdd_receita.collect()
        linhas = [(user_id, f"{receita:.2f}") for user_id, receita in pares]
        escrever_csv(saida, ("user_id", "revenue"), linhas)
    finally:
        if sessao_propria:
            sessao.stop()
