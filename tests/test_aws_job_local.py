"""Testes locais do job PySpark da Parte B (aws-lab/job/etl_mercadofacil.py)."""

from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from pyspark.sql import SparkSession

from mercadofacil import spark_utils, sql

RAIZ = Path(__file__).resolve().parent.parent
JOB_PATH = RAIZ / "aws-lab" / "job" / "etl_mercadofacil.py"


def _carregar_modulo_job():
    """Carrega aws-lab/job/etl_mercadofacil.py dinamicamente para testes."""
    spec = importlib.util.spec_from_file_location("etl_mercadofacil", JOB_PATH)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def sessao_spark_parte_b() -> Iterator[SparkSession]:
    """Sessao Spark compartilhada nos testes do job Medalhao."""
    sessao = spark_utils.criar_sessao_spark("mercadofacil-testes-aws-job")
    yield sessao
    sessao.stop()


def test_job_medalhao_execucao_local_regras_quarentena_e_gold(
    sessao_spark_parte_b: SparkSession,
    tmp_path: Path,
) -> None:
    """Executa o job PySpark em disco sobre volume menor + 6 tipos de erro injetados."""
    dir_raw = tmp_path / "raw"
    dir_out = tmp_path / "lake"
    dir_raw.mkdir(parents=True, exist_ok=True)

    # 1. Gera volume reduzido deterministico usando o gerador oficial (500 eventos)
    proc = subprocess.run(
        [
            sys.executable,
            str(RAIZ / "gerar_dados.py"),
            "--modo",
            "escala",
            "--seed",
            "42",
            "--volume",
            "500",
            "--saida",
            str(dir_raw),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr

    # Calcula gabarito de receita por categoria usando o estagio sql da Parte A
    csv_sql = tmp_path / "sql_referencia.csv"
    sql.executar(dir_raw, csv_sql, spark=sessao_spark_parte_b)
    with csv_sql.open("r", encoding="utf-8", newline="") as arq:
        receita_esperada = {
            linha["category"]: float(linha["revenue"]) for linha in csv.DictReader(arq)
        }

    # 2. Injeta 6 registros invalidos cobrindo todas as regras da camada silver
    primeira_linha_valida = (
        (dir_raw / "events.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    linhas_invalidas = [
        "{json_quebrado_sem_fechar",  # 1. json_corrompido
        json.dumps(  # 2. campo_obrigatorio_nulo
            {
                "event_id": None,
                "user_id": 1001,
                "product_id": 2000,
                "event_type": "view",
                "price": 10.0,
                "ts": 1704067200,
            }
        ),
        json.dumps(  # 3. tipo_invalido
            {
                "event_id": "evt-bad-type",
                "user_id": "nao_inteiro",
                "product_id": 2000,
                "event_type": "view",
                "price": "abc",
                "ts": 1704067200,
            }
        ),
        json.dumps(  # 4. event_type_invalido
            {
                "event_id": "evt-bad-domain",
                "user_id": 1001,
                "product_id": 2000,
                "event_type": "refund_desconhecido",
                "price": 50.0,
                "ts": 1704067200,
            }
        ),
        json.dumps(  # 5. preco_invalido
            {
                "event_id": "evt-bad-price",
                "user_id": 1001,
                "product_id": 2000,
                "event_type": "purchase",
                "price": -15.50,
                "ts": 1704067200,
            }
        ),
        primeira_linha_valida,  # 6. duplicata_event_id
    ]
    with (dir_raw / "events.jsonl").open("a", encoding="utf-8", newline="\n") as arq:
        for linha in linhas_invalidas:
            arq.write(linha + "\n")

    # 3. Executa o job da Parte B localmente em disco
    modulo_job = _carregar_modulo_job()
    metricas = modulo_job.executar_etl(
        input_base=str(dir_raw),
        output_base=str(dir_out),
        shuffle_partitions=4,
        spark=sessao_spark_parte_b,
    )

    # 4. Valida camada silver (500 eventos validos, 0 duplicatas)
    assert metricas["silver_events"] == 500
    assert metricas["quarentena_events"] == 6
    assert metricas["quarentena_products"] == 0

    df_silver = sessao_spark_parte_b.read.parquet(str(dir_out / "silver" / "events"))
    assert df_silver.select("event_id").distinct().count() == 500
    assert "ano_mes" in df_silver.columns
    assert "event_ts" in df_silver.columns

    # 5. Valida camada quarentena com todos os 6 motivos distintos
    df_quar = sessao_spark_parte_b.read.parquet(str(dir_out / "quarentena" / "events"))
    motivos = {row["motivo_rejeicao"] for row in df_quar.select("motivo_rejeicao").collect()}
    assert motivos == {
        "json_corrompido",
        "campo_obrigatorio_nulo",
        "tipo_invalido",
        "event_type_invalido",
        "preco_invalido",
        "duplicata_event_id",
    }

    # 6. Valida gold/receita_por_categoria batendo exatamente com o estagio sql
    df_rec = sessao_spark_parte_b.read.parquet(
        str(dir_out / "gold" / "receita_por_categoria")
    )
    receita_gold = {
        row["category"]: round(float(row["revenue"]), 2)
        for row in df_rec.collect()
    }
    assert receita_gold == receita_esperada

    # 7. Valida 2a tabela de negocio (funil_categoria_mes) e par fisico para Athena
    df_funil = sessao_spark_parte_b.read.parquet(
        str(dir_out / "gold" / "funil_categoria_mes")
    )
    assert df_funil.count() > 0

    df_sem_part = sessao_spark_parte_b.read.parquet(
        str(dir_out / "gold" / "eventos_sem_particao")
    )
    df_por_mes = sessao_spark_parte_b.read.parquet(
        str(dir_out / "gold" / "eventos_por_mes")
    )
    assert df_sem_part.count() == 500
    assert df_por_mes.count() == 500

    # Confirma existencia fisica de subdiretorios de particao ano_mes=*
    particoes_fisicas = list((dir_out / "gold" / "eventos_por_mes").glob("ano_mes=*"))
    assert len(particoes_fisicas) >= 1


def test_parse_args_ignora_flags_extras_do_glue() -> None:
    """Confirma compatibilidade com flags injetadas automaticamente pelo AWS Glue 4.0."""
    modulo_job = _carregar_modulo_job()
    args = modulo_job.parse_args(
        [
            "--JOB_NAME",
            "mercadofacil-etl-medalhao",
            "--JOB_RUN_ID",
            "jr_12345",
            "--input-base",
            "s3://meu-bucket/raw",
            "--output-base",
            "s3://meu-bucket",
        ]
    )
    assert args.input_base == "s3://meu-bucket/raw"
    assert args.output_base == "s3://meu-bucket"
