"""Testes automatizados da Fase 2: ambiente Docker, run.sh (LF) e contrato CLI."""

from __future__ import annotations

import importlib.metadata
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
RUN_SH = RAIZ / "run.sh"


def test_run_sh_usa_quebra_de_linha_lf() -> None:
    """Garante que run.sh nao possui bytes CRLF (\\r) que quebram no Linux."""
    conteudo = RUN_SH.read_bytes()
    assert b"\r" not in conteudo, "run.sh contem CRLF; deve usar apenas LF."
    assert conteudo.startswith(b"#!/usr/bin/env bash\n")


def test_pacotes_pinados_em_requirements() -> None:
    """Confirma que todas as versoes exatas de requirements.txt estao instaladas."""
    esperados = {
        "pyspark": "3.5.1",
        "pytest": "8.2.2",
        "hypothesis": "6.168.0",
        "numpy": "1.26.4",
        "pandas": "2.2.2",
        "pyarrow": "15.0.2",
        "scikit-learn": "1.4.2",
    }
    for pacote, versao_esperada in esperados.items():
        versao_atual = importlib.metadata.version(pacote)
        assert versao_atual == versao_esperada, (
            f"{pacote}: esperado {versao_esperada}, encontrado {versao_atual}"
        )


def test_python_e_java_compativeis() -> None:
    """Valida Python 3.10, JAVA_HOME funcional e OpenJDK 17 para o PySpark."""
    assert sys.version_info[:2] == (3, 10), f"Esperado Python 3.10, obtido {sys.version}"
    if os.name == "posix" and RAIZ == Path("/app"):
        java_home = os.environ.get("JAVA_HOME", "")
        assert java_home, "JAVA_HOME nao definido no container."
        java_bin = Path(java_home) / "bin" / "java"
        assert java_bin.exists() and os.access(java_bin, os.X_OK), (
            f"Binario Java ausente ou sem permissao em {java_bin}"
        )
    proc = subprocess.run(
        ["java", "-version"],
        capture_output=True,
        text=True,
        check=False,
    )
    saida = proc.stdout + proc.stderr
    assert proc.returncode == 0, f"java -version falhou: {saida}"
    assert "17." in saida, f"Esperado OpenJDK 17, obtido: {saida}"


def test_pyspark_executa_offline_em_network_none() -> None:
    """Garante que o PySpark inicializa sem resolver DNS/hostname externo."""
    from pyspark.sql import SparkSession

    spark = (
        SparkSession.builder.master("local[1]")
        .appName("teste-ambiente-offline")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    try:
        df = spark.read.parquet(str(RAIZ / "data" / "amostra" / "events.parquet"))
        assert df.count() == 60
    finally:
        spark.stop()


def test_arquivos_locais_proibidos_ausentes_no_container() -> None:
    """Confirma que .agents/ e .git/ nao foram copiados para dentro da imagem."""
    if os.name == "posix" and RAIZ == Path("/app"):
        assert not (RAIZ / ".agents").exists()
        assert not (RAIZ / ".git").exists()
        assert not (RAIZ / "aws-lab" / "data").exists()


@pytest.mark.skipif(os.name != "posix", reason="Validacao de ./run.sh exige ambiente Linux/POSIX.")
@pytest.mark.parametrize(
    "args",
    [
        [],
        ["estagio_invalido", "--input", "/app/data/amostra/titles.txt", "--output", "/tmp/out.csv"],
        ["wordcount", "--output", "/tmp/out.csv"],
        ["wordcount", "--input", "/caminho/que/nao/existe.txt", "--output", "/tmp/out.csv"],
        ["wordcount", "--input", "/app/data/amostra/titles.txt"],
        ["api", "--input", "/app/data/amostra/titles.txt"],
        ["api", "--input", "/app/data/amostra", "--port", "nao_numero"],
    ],
)
def test_run_sh_retorna_erro_para_chamadas_invalidas_de_outro_pwd(args: list[str]) -> None:
    """Verifica codigo != 0 em chamadas invalidas mesmo executando a partir de /tmp."""
    proc = subprocess.run(
        [str(RUN_SH), *args],
        cwd="/tmp",
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, (
        f"Esperado exit code != 0 para {args}, obteve 0 (stdout={proc.stdout!r})"
    )


@pytest.mark.skipif(os.name != "posix", reason="Validacao de ./run.sh exige ambiente Linux/POSIX.")
def test_run_sh_aceita_sintaxe_flag_igual_valor(tmp_path: Path) -> None:
    """Garante que --input=... e --output=... funcionam de ponta a ponta."""
    saida = tmp_path / "teste_eq.csv"
    proc = subprocess.run(
        [
            str(RUN_SH),
            "wordcount",
            f"--input={RAIZ / 'data' / 'amostra' / 'titles.txt'}",
            f"--output={saida}",
        ],
        cwd="/tmp",
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert saida.is_file()
