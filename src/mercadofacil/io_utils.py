"""Utilitarios padronizados de leitura/escrita UTF-8 (LF) e consolidacao Spark."""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from typing import Any, Iterable, Sequence


def formatar_decimal_2(valor: float) -> str:
    """Formata valores monetarios ou percentuais com exatamente 2 casas decimais."""
    return f"{float(valor):.2f}"


def escrever_csv(
    caminho: Path,
    cabecalho: Sequence[str],
    linhas: Iterable[Sequence[Any]],
) -> None:
    """Grava arquivo CSV em UTF-8, separador virgula e quebra de linha LF."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, delimiter=",", lineterminator="\n")
        escritor.writerow(cabecalho)
        for linha in linhas:
            escritor.writerow(linha)


def escrever_json(caminho: Path, dados: Any) -> None:
    """Grava arquivo JSON em UTF-8 com chaves ordenadas e quebra LF."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(dados, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    caminho.write_text(texto, encoding="utf-8", newline="\n")


def consolidar_csv_spark(
    diretorio_particoes: Path,
    caminho_saida: Path,
    cabecalho: Sequence[str],
) -> None:
    """Consolida arquivos part-*.csv gerados pelo Spark em um unico arquivo CSV.

    Remove o diretorio temporario de particoes ao final, mesmo em caso de erro.
    """
    try:
        particoes = sorted(diretorio_particoes.glob("part-*.csv"))
        linhas_dados: list[str] = []
        for particao in particoes:
            conteudo = particao.read_text(encoding="utf-8")
            for idx, linha in enumerate(conteudo.splitlines()):
                if idx == 0:
                    continue
                if linha != "":
                    linhas_dados.append(linha)

        caminho_saida.parent.mkdir(parents=True, exist_ok=True)
        saida_linhas = [",".join(cabecalho), *linhas_dados]
        caminho_saida.write_text(
            "\n".join(saida_linhas) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    finally:
        if diretorio_particoes.exists():
            shutil.rmtree(diretorio_particoes, ignore_errors=True)
