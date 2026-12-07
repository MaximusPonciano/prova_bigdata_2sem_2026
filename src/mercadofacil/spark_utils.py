"""Factory de SparkSession configurada para execucao local 100% offline."""

from __future__ import annotations

import os

from pyspark.sql import SparkSession


def criar_sessao_spark(nome_app: str) -> SparkSession:
    """Cria uma SparkSession local sem dependencia de rede externa ou UI."""
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    sessao = (
        SparkSession.builder.master("local[*]")
        .appName(nome_app)
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    sessao.sparkContext.setLogLevel("ERROR")
    return sessao
