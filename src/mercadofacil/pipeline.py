"""Estagio pipeline: orquestracao integrada dos estagios ate pipeline_summary.json."""

from __future__ import annotations

import csv
import json
import tempfile
from pathlib import Path
from typing import Any

from pyspark.sql import SparkSession

from mercadofacil import dw, ml, nlp, nosql, rdd, sql, stream, viz, wordcount
from mercadofacil.io_utils import escrever_json
from mercadofacil.spark_utils import criar_sessao_spark


def _ler_event_counts(caminho: Path) -> dict[str, int]:
    """Carrega event_counts.csv como dicionario ordenado {event_type: count}."""
    resultado: dict[str, int] = {}
    with caminho.open("r", encoding="utf-8", newline="") as arquivo:
        for linha in csv.DictReader(arquivo):
            resultado[str(linha["event_type"])] = int(linha["count"])
    return dict(sorted(resultado.items()))


def _contar_linhas_csv(caminho: Path) -> int:
    """Conta a quantidade de registros de dados de um arquivo CSV."""
    with caminho.open("r", encoding="utf-8", newline="") as arquivo:
        return sum(1 for _ in csv.DictReader(arquivo))


def _ler_categorias_ranqueadas(caminho: Path) -> list[str]:
    """Extrai a lista de categorias ordenadas por rank crescente de top_categories.csv."""
    with caminho.open("r", encoding="utf-8", newline="") as arquivo:
        linhas = sorted(csv.DictReader(arquivo), key=lambda reg: int(reg["rank"]))
    return [str(reg["category"]) for reg in linhas]


def _ler_sentiment_counts(caminho: Path) -> dict[str, int]:
    """Agrega contagem de sentimentos garantindo sempre as chaves neg, neu e pos."""
    contagem: dict[str, int] = {"neg": 0, "neu": 0, "pos": 0}
    with caminho.open("r", encoding="utf-8", newline="") as arquivo:
        for linha in csv.DictReader(arquivo):
            sentimento = str(linha["sentiment"])
            if sentimento in contagem:
                contagem[sentimento] += 1
    return contagem


def executar(
    entrada: Path,
    saida: Path,
    spark: SparkSession | None = None,
) -> None:
    """Executa os estagios sobre o diretorio bruto e grava pipeline_summary.json."""
    if not entrada.is_dir():
        raise ValueError(f"O estagio 'pipeline' exige um diretorio em --input: {entrada}")

    sessao_propria = spark is None
    sessao = spark or criar_sessao_spark("mercadofacil-pipeline")

    try:
        with tempfile.TemporaryDirectory(prefix="mf_pipeline_") as dir_tmp:
            tmp = Path(dir_tmp)
            arq_wc = tmp / "wordcount.csv"
            arq_stream = tmp / "event_counts.csv"
            arq_nosql = tmp / "catalog_query.json"
            arq_rdd = tmp / "revenue_by_user.csv"
            arq_sql = tmp / "revenue_by_category.csv"
            arq_dw = tmp / "top_categories.csv"
            arq_viz = tmp / "dashboard_dataset.csv"
            arq_ml = tmp / "ml_metrics.json"
            arq_nlp = tmp / "sentiment.csv"

            if (entrada / "titles.txt").is_file():
                wordcount.executar(entrada / "titles.txt", arq_wc)
            stream.executar(entrada / "events.jsonl", arq_stream, spark=sessao)
            nosql.executar(entrada / "products.json", arq_nosql)
            rdd.executar(entrada / "events.jsonl", arq_rdd, spark=sessao)
            sql.executar(entrada, arq_sql, spark=sessao)
            dw.executar(arq_sql, arq_dw)
            viz.executar(arq_dw, arq_viz)
            ml.executar(entrada / "features.parquet", arq_ml)
            nlp.executar(entrada / "reviews.jsonl", arq_nlp)

            categorias_ranqueadas = _ler_categorias_ranqueadas(arq_dw)
            ml_dados = json.loads(arq_ml.read_text(encoding="utf-8"))
            products_por_categoria = json.loads(arq_nosql.read_text(encoding="utf-8"))

            resumo: dict[str, Any] = {
                "categorias_ranqueadas": categorias_ranqueadas,
                "event_counts": _ler_event_counts(arq_stream),
                "ml_accuracy": float(ml_dados["accuracy"]),
                "products_por_categoria": products_por_categoria,
                "sentiment_counts": _ler_sentiment_counts(arq_nlp),
                "top_category": categorias_ranqueadas[0] if categorias_ranqueadas else "",
                "usuarios_com_receita": _contar_linhas_csv(arq_rdd),
            }
            escrever_json(saida, resumo)
    finally:
        if sessao_propria:
            sessao.stop()
