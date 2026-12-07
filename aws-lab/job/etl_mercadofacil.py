"""Job PySpark Medalhao da MercadoFacil (AWS Glue 4.0 / execucao local em disco).

Arquitetura em tres camadas:
- raw/       : leitura dos arquivos brutos sem alteracao (events.jsonl e products)
- silver/    : Parquet tipado, deduplicado e validado + quarentena/ com motivo
- gold/      : tabelas analiticas de negocio e par fisico para comparacao no Athena

Compatibilidade:
- Compativel com Spark 3.3 (AWS Glue 4.0) e Spark 3.5.1 (container Docker local).
- Sem dependencia obrigatoria de `awsglue`: aceita caminhos locais e URIs `s3://`.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Sequence

from pyspark.sql import DataFrame, SparkSession, Window, functions as F
from pyspark.sql.types import StringType, StructField, StructType

EVENT_TYPES_VALIDOS: tuple[str, ...] = ("view", "add_to_cart", "purchase")

SCHEMA_EVENTS_RAW = StructType(
    [
        StructField("event_id", StringType(), True),
        StructField("user_id", StringType(), True),
        StructField("product_id", StringType(), True),
        StructField("event_type", StringType(), True),
        StructField("price", StringType(), True),
        StructField("ts", StringType(), True),
        StructField("_corrupt_record", StringType(), True),
    ]
)


def _juntar_caminho(base: str, *partes: str) -> str:
    """Concatena caminhos mantendo '/' valido tanto para disco local quanto s3://."""
    limpo = base.rstrip("/")
    sufixo = "/".join(p.strip("/") for p in partes if p)
    return f"{limpo}/{sufixo}" if sufixo else limpo


def criar_sessao_spark(nome_app: str, shuffle_partitions: int) -> SparkSession:
    """Cria ou reutiliza SparkSession compativel com Glue 4.0 e container offline."""
    builder = (
        SparkSession.builder.appName(nome_app)
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", str(shuffle_partitions))
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
    )
    if "GLUE_VERSION" not in os.environ:
        os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
        builder = (
            builder.master("local[*]")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.ui.enabled", "false")
        )
    sessao = builder.getOrCreate()
    sessao.sparkContext.setLogLevel("WARN")
    return sessao


def ler_produtos_raw(spark: SparkSession, input_base: str) -> DataFrame:
    """Le o catalogo de produtos em Parquet (padrao) ou JSON a partir de raw/."""
    caminho_parquet = _juntar_caminho(input_base, "products.parquet")
    caminho_json = _juntar_caminho(input_base, "products.json")

    if not input_base.startswith("s3://"):
        if Path(caminho_parquet).exists():
            return spark.read.parquet(caminho_parquet)
        return spark.read.option("multiLine", "true").json(caminho_json)

    try:
        return spark.read.parquet(caminho_parquet)
    except Exception:  # noqa: BLE001 - fallback caso apenas products.json tenha sido enviado
        return spark.read.option("multiLine", "true").json(caminho_json)


def validar_produtos_silver(df_raw: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Tipa, valida e deduplica o catalogo de produtos separando rejeitados."""
    df_cast = (
        df_raw.select(
            F.col("product_id").cast("string").alias("raw_product_id"),
            F.col("category").cast("string").alias("raw_category"),
            F.col("brand").cast("string").alias("raw_brand"),
            F.col("price").cast("string").alias("raw_price"),
            F.col("title").cast("string").alias("raw_title"),
        )
        .withColumn("_ordem_leitura", F.monotonically_increasing_id())
        .withColumn("product_id_num", F.col("raw_product_id").cast("bigint"))
        .withColumn("price_num", F.col("raw_price").cast("double"))
    )

    nulo_obrigatorio = (
        F.col("raw_product_id").isNull()
        | (F.trim(F.col("raw_product_id")) == "")
        | F.col("raw_category").isNull()
        | (F.trim(F.col("raw_category")) == "")
        | F.col("raw_brand").isNull()
        | (F.trim(F.col("raw_brand")) == "")
        | F.col("raw_price").isNull()
        | (F.trim(F.col("raw_price")) == "")
        | F.col("raw_title").isNull()
        | (F.trim(F.col("raw_title")) == "")
    )

    tipo_invalido = (
        F.col("product_id_num").isNull()
        | (~F.col("raw_product_id").rlike("^[0-9]+$"))
        | F.col("price_num").isNull()
        | F.isnan(F.col("price_num"))
    )

    preco_invalido = (F.col("price_num") <= F.lit(0.0)) | (
        F.col("price_num") == F.lit(float("inf"))
    )

    df_avaliado = df_cast.withColumn(
        "motivo_base",
        F.when(nulo_obrigatorio, F.lit("campo_obrigatorio_nulo"))
        .when(tipo_invalido, F.lit("tipo_invalido"))
        .when(preco_invalido, F.lit("preco_invalido"))
        .otherwise(F.lit(None).cast("string")),
    )

    janela_dup = Window.partitionBy("product_id_num").orderBy(F.col("_ordem_leitura").asc())
    df_com_dup = df_avaliado.withColumn(
        "_rn",
        F.when(F.col("motivo_base").isNull(), F.row_number().over(janela_dup)).otherwise(
            F.lit(0)
        ),
    ).withColumn(
        "motivo_rejeicao",
        F.when(F.col("motivo_base").isNotNull(), F.col("motivo_base"))
        .when(F.col("_rn") > F.lit(1), F.lit("duplicata_product_id"))
        .otherwise(F.lit(None).cast("string")),
    )

    df_silver = df_com_dup.filter(F.col("motivo_rejeicao").isNull()).select(
        F.col("product_id_num").alias("product_id"),
        F.trim(F.col("raw_category")).alias("category"),
        F.trim(F.col("raw_brand")).alias("brand"),
        F.round(F.col("price_num"), 2).alias("price"),
        F.trim(F.col("raw_title")).alias("title"),
    )

    df_quarentena = (
        df_com_dup.filter(F.col("motivo_rejeicao").isNotNull())
        .select(
            F.col("raw_product_id").alias("product_id"),
            F.col("raw_category").alias("category"),
            F.col("raw_brand").alias("brand"),
            F.col("raw_price").alias("price"),
            F.col("raw_title").alias("title"),
            F.col("motivo_rejeicao"),
        )
        .withColumn("processado_em", F.current_timestamp())
    )

    return df_silver, df_quarentena


def validar_eventos_silver(df_raw: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Aplica as 5 regras da camada silver sobre events.jsonl e separa quarentena."""
    df_prep = (
        df_raw.withColumn("_ordem_leitura", F.monotonically_increasing_id())
        .withColumn("user_id_num", F.col("user_id").cast("bigint"))
        .withColumn("product_id_num", F.col("product_id").cast("bigint"))
        .withColumn("ts_num", F.col("ts").cast("bigint"))
        .withColumn("price_num", F.col("price").cast("double"))
    )

    json_corrompido = F.col("_corrupt_record").isNotNull()

    nulo_obrigatorio = (
        F.col("event_id").isNull()
        | (F.trim(F.col("event_id")) == "")
        | F.col("user_id").isNull()
        | (F.trim(F.col("user_id")) == "")
        | F.col("product_id").isNull()
        | (F.trim(F.col("product_id")) == "")
        | F.col("event_type").isNull()
        | (F.trim(F.col("event_type")) == "")
        | F.col("price").isNull()
        | (F.trim(F.col("price")) == "")
        | F.col("ts").isNull()
        | (F.trim(F.col("ts")) == "")
    )

    tipo_invalido = (
        F.col("user_id_num").isNull()
        | (~F.col("user_id").rlike("^[0-9]+$"))
        | F.col("product_id_num").isNull()
        | (~F.col("product_id").rlike("^[0-9]+$"))
        | F.col("ts_num").isNull()
        | (~F.col("ts").rlike("^[0-9]+$"))
        | F.col("price_num").isNull()
        | F.isnan(F.col("price_num"))
    )

    event_type_invalido = ~F.col("event_type").isin(*EVENT_TYPES_VALIDOS)

    preco_invalido = (F.col("price_num") <= F.lit(0.0)) | (
        F.col("price_num") == F.lit(float("inf"))
    )

    df_avaliado = df_prep.withColumn(
        "_event_id_norm",
        F.trim(F.col("event_id")),
    ).withColumn(
        "motivo_base",
        F.when(json_corrompido, F.lit("json_corrompido"))
        .when(nulo_obrigatorio, F.lit("campo_obrigatorio_nulo"))
        .when(tipo_invalido, F.lit("tipo_invalido"))
        .when(event_type_invalido, F.lit("event_type_invalido"))
        .when(preco_invalido, F.lit("preco_invalido"))
        .otherwise(F.lit(None).cast("string")),
    )

    janela_dup = Window.partitionBy("_event_id_norm").orderBy(
        F.col("ts_num").asc(),
        F.col("_ordem_leitura").asc(),
    )
    df_com_dup = df_avaliado.withColumn(
        "_rn",
        F.when(F.col("motivo_base").isNull(), F.row_number().over(janela_dup)).otherwise(
            F.lit(0)
        ),
    ).withColumn(
        "motivo_rejeicao",
        F.when(F.col("motivo_base").isNotNull(), F.col("motivo_base"))
        .when(F.col("_rn") > F.lit(1), F.lit("duplicata_event_id"))
        .otherwise(F.lit(None).cast("string")),
    )

    df_silver = (
        df_com_dup.filter(F.col("motivo_rejeicao").isNull())
        .select(
            F.trim(F.col("event_id")).alias("event_id"),
            F.col("user_id_num").alias("user_id"),
            F.col("product_id_num").alias("product_id"),
            F.trim(F.col("event_type")).alias("event_type"),
            F.round(F.col("price_num"), 2).alias("price"),
            F.col("ts_num").alias("ts"),
        )
        .withColumn("event_ts", F.to_timestamp(F.from_unixtime(F.col("ts"))))
        .withColumn("ano_mes", F.date_format(F.col("event_ts"), "yyyy-MM"))
    )

    df_quarentena = (
        df_com_dup.filter(F.col("motivo_rejeicao").isNotNull())
        .select(
            F.col("event_id"),
            F.col("user_id"),
            F.col("product_id"),
            F.col("event_type"),
            F.col("price"),
            F.col("ts"),
            F.col("_corrupt_record"),
            F.col("motivo_rejeicao"),
        )
        .withColumn("processado_em", F.current_timestamp())
    )

    return df_silver, df_quarentena


def construir_tabelas_gold(
    df_events_silver: DataFrame,
    df_products_silver: DataFrame,
) -> dict[str, DataFrame]:
    """Constroi as tabelas de negocio da camada gold e o par fisico para o Athena."""
    df_enriquecido = df_events_silver.alias("e").join(
        F.broadcast(df_products_silver.alias("p")),
        on=F.col("e.product_id") == F.col("p.product_id"),
        how="inner",
    ).select(
        F.col("e.event_id").alias("event_id"),
        F.col("e.user_id").alias("user_id"),
        F.col("e.product_id").alias("product_id"),
        F.col("p.category").alias("category"),
        F.col("p.brand").alias("brand"),
        F.col("e.event_type").alias("event_type"),
        F.col("e.price").alias("price"),
        F.col("e.ts").alias("ts"),
        F.col("e.event_ts").alias("event_ts"),
        F.col("e.ano_mes").alias("ano_mes"),
    )

    # Tabela 1 (obrigatoria): receita por categoria (mesma regra do estagio sql)
    df_receita_categoria = (
        df_enriquecido.filter(F.col("event_type") == F.lit("purchase"))
        .groupBy("category")
        .agg(
            F.round(
                F.sum(F.col("price").cast("decimal(18, 2)")),
                2,
            )
            .cast("double")
            .alias("revenue"),
            F.count(F.lit(1)).alias("qtd_compras"),
        )
        .orderBy(F.col("category").asc())
    )

    # Tabela 2 (negocio): funil de conversao e receita por categoria e mes
    df_funil_categoria_mes = (
        df_enriquecido.groupBy("ano_mes", "category")
        .agg(
            F.sum(F.when(F.col("event_type") == "view", 1).otherwise(0)).alias("qtd_views"),
            F.sum(F.when(F.col("event_type") == "add_to_cart", 1).otherwise(0)).alias(
                "qtd_add_to_cart"
            ),
            F.sum(F.when(F.col("event_type") == "purchase", 1).otherwise(0)).alias(
                "qtd_purchases"
            ),
            F.round(
                F.coalesce(
                    F.sum(
                        F.when(
                            F.col("event_type") == "purchase",
                            F.col("price").cast("decimal(18, 2)"),
                        )
                    ),
                    F.lit(0),
                ),
                2,
            )
            .cast("double")
            .alias("receita_total"),
        )
        .withColumn(
            "taxa_conversao_pct",
            F.when(
                F.col("qtd_views") > 0,
                F.round((F.col("qtd_purchases") * F.lit(100.0)) / F.col("qtd_views"), 2),
            ).otherwise(F.lit(0.0)),
        )
        .orderBy(F.col("ano_mes").asc(), F.col("category").asc())
    )

    return {
        "receita_por_categoria": df_receita_categoria,
        "funil_categoria_mes": df_funil_categoria_mes,
        "eventos_enriquecidos": df_enriquecido,
    }


def executar_etl(
    input_base: str,
    output_base: str,
    shuffle_partitions: int = 16,
    spark: SparkSession | None = None,
) -> dict[str, int]:
    """Executa o pipeline completo raw -> silver/quarentena -> gold e retorna metricas."""
    sessao_propria = spark is None
    sessao = spark or criar_sessao_spark("mercadofacil-etl-medalhao", shuffle_partitions)

    try:
        caminho_events_raw = _juntar_caminho(input_base, "events.jsonl")
        df_events_raw = (
            sessao.read.schema(SCHEMA_EVENTS_RAW)
            .option("mode", "PERMISSIVE")
            .option("columnNameOfCorruptRecord", "_corrupt_record")
            .json(caminho_events_raw)
        )
        df_products_raw = ler_produtos_raw(sessao, input_base)

        df_events_silver, df_events_quarentena = validar_eventos_silver(df_events_raw)
        df_products_silver, df_products_quarentena = validar_produtos_silver(df_products_raw)

        # Persiste silver e quarentena em Parquet (Snappy)
        df_events_silver.write.mode("overwrite").parquet(
            _juntar_caminho(output_base, "silver", "events")
        )
        df_products_silver.write.mode("overwrite").parquet(
            _juntar_caminho(output_base, "silver", "products")
        )
        df_events_quarentena.write.mode("overwrite").parquet(
            _juntar_caminho(output_base, "quarentena", "events")
        )
        df_products_quarentena.write.mode("overwrite").parquet(
            _juntar_caminho(output_base, "quarentena", "products")
        )

        # Rele a camada silver gravada para derivar gold de forma desacoplada
        df_ev_s = sessao.read.parquet(_juntar_caminho(output_base, "silver", "events"))
        df_pr_s = sessao.read.parquet(_juntar_caminho(output_base, "silver", "products"))
        tabelas_gold = construir_tabelas_gold(df_ev_s, df_pr_s)

        tabelas_gold["receita_por_categoria"].write.mode("overwrite").parquet(
            _juntar_caminho(output_base, "gold", "receita_por_categoria")
        )
        tabelas_gold["funil_categoria_mes"].write.mode("overwrite").parquet(
            _juntar_caminho(output_base, "gold", "funil_categoria_mes")
        )

        # Par fisico para experimento no Athena: mesma tabela sem particao vs particionada por ano_mes
        df_enriq = tabelas_gold["eventos_enriquecidos"]
        df_enriq.write.mode("overwrite").parquet(
            _juntar_caminho(output_base, "gold", "eventos_sem_particao")
        )
        df_enriq.repartition("ano_mes").write.mode("overwrite").partitionBy(
            "ano_mes"
        ).parquet(_juntar_caminho(output_base, "gold", "eventos_por_mes"))

        metricas = {
            "silver_events": df_ev_s.count(),
            "silver_products": df_pr_s.count(),
            "quarentena_events": sessao.read.parquet(
                _juntar_caminho(output_base, "quarentena", "events")
            ).count(),
            "quarentena_products": sessao.read.parquet(
                _juntar_caminho(output_base, "quarentena", "products")
            ).count(),
            "gold_receita_categorias": sessao.read.parquet(
                _juntar_caminho(output_base, "gold", "receita_por_categoria")
            ).count(),
            "gold_funil_linhas": sessao.read.parquet(
                _juntar_caminho(output_base, "gold", "funil_categoria_mes")
            ).count(),
        }
        print(f"ETL Medalhao concluido com sucesso: {metricas}")
        return metricas
    finally:
        if sessao_propria:
            sessao.stop()


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parseia argumentos aceitando flags extras injetadas pelo AWS Glue 4.0."""
    parser = argparse.ArgumentParser(
        description="Job PySpark Medalhao (raw -> silver/quarentena -> gold) da MercadoFacil."
    )
    parser.add_argument(
        "--input-base",
        required=True,
        help="Diretorio local ou URI s3://<bucket>/raw com os arquivos brutos.",
    )
    parser.add_argument(
        "--output-base",
        required=True,
        help="Diretorio local ou URI s3://<bucket> raiz para silver/, quarentena/ e gold/.",
    )
    parser.add_argument(
        "--shuffle-partitions",
        type=int,
        default=16,
        help="Numero de particoes de shuffle do Spark (padrao: 16).",
    )
    args, _ = parser.parse_known_args(argv)
    return args


def main(argv: Sequence[str] | None = None) -> int:
    """Ponto de entrada CLI/Glue."""
    args = parse_args(argv)
    executar_etl(
        input_base=args.input_base,
        output_base=args.output_base,
        shuffle_partitions=args.shuffle_partitions,
    )
    return 0


if __name__ == "__main__":
    # AWS Glue 4.0 trata `raise SystemExit(0)` como falha de job; encerra normalmente em sucesso.
    main(sys.argv[1:])
