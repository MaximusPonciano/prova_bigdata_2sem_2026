"""Testes do Bloco 3.2: stream (Structured Streaming), rdd (RDD puro) e sql (Spark SQL)."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from pyspark.sql import SparkSession

from mercadofacil import rdd, spark_utils, sql, stream

AMOSTRA = Path(__file__).resolve().parent.parent / "data" / "amostra"


@pytest.fixture(scope="module")
def sessao_spark() -> Iterator[SparkSession]:
    """Reutiliza uma unica SparkSession nos testes do modulo para velocidade."""
    sessao = spark_utils.criar_sessao_spark("mercadofacil-testes-bloco2")
    yield sessao
    sessao.stop()


def test_stream_contagem_acumulada_amostra(sessao_spark, tmp_path: Path) -> None:
    """Valida contagem por event_type via Structured Streaming na amostra."""
    saida = tmp_path / "event_counts.csv"
    stream.executar(AMOSTRA / "events.jsonl", saida, spark=sessao_spark)

    linhas = saida.read_text(encoding="utf-8").splitlines()
    assert linhas == [
        "event_type,count",
        "add_to_cart,14",
        "purchase,6",
        "view,40",
    ]
    assert b"\r" not in saida.read_bytes()


def test_rdd_ordenacao_numerica_e_somente_compras(sessao_spark, tmp_path: Path) -> None:
    """Garante ordenacao numerica (2 antes de 10) e soma exata de purchases."""
    entrada = tmp_path / "events.jsonl"
    eventos = [
        {"event_id": "e1", "user_id": 10, "product_id": 1, "event_type": "purchase", "price": 15.10, "ts": 1},
        {"event_id": "e2", "user_id": 2, "product_id": 1, "event_type": "purchase", "price": 10.20, "ts": 2},
        {"event_id": "e3", "user_id": 2, "product_id": 1, "event_type": "purchase", "price": 5.30, "ts": 3},
        {"event_id": "e4", "user_id": 1, "product_id": 1, "event_type": "view", "price": 999.99, "ts": 4},
    ]
    entrada.write_text("\n".join(json.dumps(e) for e in eventos) + "\n", encoding="utf-8")
    saida = tmp_path / "revenue_by_user.csv"

    rdd.executar(entrada, saida, spark=sessao_spark)

    linhas = saida.read_text(encoding="utf-8").splitlines()
    assert linhas == [
        "user_id,revenue",
        "2,15.50",
        "10,15.10",
    ]


def test_rdd_sobre_amostra(sessao_spark, tmp_path: Path) -> None:
    """Valida receita por usuario e soma total na amostra."""
    saida = tmp_path / "revenue_by_user.csv"
    rdd.executar(AMOSTRA / "events.jsonl", saida, spark=sessao_spark)

    with saida.open("r", encoding="utf-8") as arq:
        linhas = list(csv.DictReader(arq))

    ids = [int(r["user_id"]) for r in linhas]
    assert ids == sorted(ids)
    total = round(sum(float(r["revenue"]) for r in linhas), 2)
    assert total == 1816.26
    for reg in linhas:
        assert len(reg["revenue"].split(".")[1]) == 2


def test_sql_sobre_amostra_e_arquivo_unico(sessao_spark, tmp_path: Path) -> None:
    """Valida receita por categoria via Spark SQL e consolidacao em arquivo unico."""
    saida = tmp_path / "revenue_by_category.csv"
    sql.executar(AMOSTRA, saida, spark=sessao_spark)

    assert saida.is_file()
    linhas = saida.read_text(encoding="utf-8").splitlines()
    assert linhas == [
        "category,revenue",
        "eletronicos,679.58",
        "livros,885.52",
        "moda,251.16",
    ]
    assert b"\r" not in saida.read_bytes()
