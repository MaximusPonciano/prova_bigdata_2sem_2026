"""Estagio stream: contagem acumulada de eventos via Spark Structured Streaming."""

from __future__ import annotations

import shutil
import tempfile
import uuid
from pathlib import Path

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

from mercadofacil.io_utils import escrever_csv
from mercadofacil.spark_utils import criar_sessao_spark

SCHEMA_EVENTOS = StructType(
    [
        StructField("event_id", StringType(), True),
        StructField("user_id", LongType(), True),
        StructField("product_id", LongType(), True),
        StructField("event_type", StringType(), True),
        StructField("price", DoubleType(), True),
        StructField("ts", LongType(), True),
    ]
)


def executar(
    entrada: Path,
    saida: Path,
    spark: SparkSession | None = None,
) -> None:
    """Consome events.jsonl como fluxo Structured Streaming e grava event_counts.csv."""
    sessao_propria = spark is None
    sessao = spark or criar_sessao_spark("mercadofacil-stream")
    nome_tabela = f"stream_event_counts_{uuid.uuid4().hex}"

    try:
        with tempfile.TemporaryDirectory(prefix="mf_stream_") as dir_tmp:
            raiz_tmp = Path(dir_tmp)
            dir_entrada = raiz_tmp / "entrada"
            dir_checkpoint = raiz_tmp / "checkpoint"
            dir_entrada.mkdir(parents=True, exist_ok=True)
            shutil.copy2(entrada, dir_entrada / "events.jsonl")

            fluxo = (
                sessao.readStream.schema(SCHEMA_EVENTOS)
                .json(str(dir_entrada))
                .filter(F.col("event_type").isNotNull())
                .groupBy("event_type")
                .count()
            )

            consulta = (
                fluxo.writeStream.outputMode("complete")
                .format("memory")
                .queryName(nome_tabela)
                .option("checkpointLocation", str(dir_checkpoint))
                .trigger(availableNow=True)
                .start()
            )
            consulta.awaitTermination()

            linhas = (
                sessao.sql(
                    f"SELECT event_type, count FROM {nome_tabela} ORDER BY event_type ASC"
                )
                .collect()
            )
            resultado = [(str(row["event_type"]), int(row["count"])) for row in linhas]
            escrever_csv(saida, ("event_type", "count"), resultado)
    finally:
        if sessao_propria:
            sessao.stop()
