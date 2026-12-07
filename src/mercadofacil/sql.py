"""Estagio sql: receita por categoria via Spark SQL sobre arquivos Parquet."""

from __future__ import annotations

import tempfile
from pathlib import Path

from pyspark.sql import SparkSession

from mercadofacil.io_utils import consolidar_csv_spark
from mercadofacil.spark_utils import criar_sessao_spark

CONSULTA_RECEITA_CATEGORIA = """
SELECT
    p.category AS category,
    PRINTF('%.2f', CAST(SUM(CAST(e.price AS DECIMAL(18, 2))) AS DOUBLE)) AS revenue
FROM events e
INNER JOIN products p
    ON e.product_id = p.product_id
WHERE e.event_type = 'purchase'
GROUP BY p.category
ORDER BY p.category ASC
"""


def executar(
    entrada: Path,
    saida: Path,
    spark: SparkSession | None = None,
) -> None:
    """Agrega receita de compras por categoria em Spark SQL e grava arquivo CSV unico."""
    arq_events = entrada / "events.parquet"
    arq_products = entrada / "products.parquet"
    if not arq_events.exists() or not arq_products.exists():
        raise FileNotFoundError(
            f"Diretorio de entrada deve conter events.parquet e products.parquet: {entrada}"
        )

    sessao_propria = spark is None
    sessao = spark or criar_sessao_spark("mercadofacil-sql")

    try:
        df_events = sessao.read.parquet(str(arq_events))
        df_products = sessao.read.parquet(str(arq_products))
        df_events.createOrReplaceTempView("events")
        df_products.createOrReplaceTempView("products")

        df_resultado = sessao.sql(CONSULTA_RECEITA_CATEGORIA)

        dir_particoes = Path(tempfile.mkdtemp(prefix="mf_sql_part_"))
        df_resultado.coalesce(1).write.mode("overwrite").option("header", "true").csv(
            str(dir_particoes)
        )
        consolidar_csv_spark(dir_particoes, saida, ("category", "revenue"))
    finally:
        if sessao_propria:
            sessao.stop()
