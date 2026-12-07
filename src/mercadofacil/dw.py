"""Estagio dw: ranking das top 5 categorias por receita."""

from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path

from mercadofacil.io_utils import escrever_csv

LIMITE_TOP_CATEGORIAS: int = 5


def executar(entrada: Path, saida: Path) -> None:
    """Le revenue_by_category.csv e grava top_categories.csv com top 5 categorias."""
    registros: list[tuple[str, Decimal]] = []
    with entrada.open("r", encoding="utf-8", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        for linha in leitor:
            categoria = str(linha["category"])
            receita = Decimal(str(linha["revenue"]))
            registros.append((categoria, receita))

    ordenados = sorted(registros, key=lambda item: (-item[1], item[0]))
    top = ordenados[:LIMITE_TOP_CATEGORIAS]

    linhas_saida = [
        (categoria, f"{receita:.2f}", rank)
        for rank, (categoria, receita) in enumerate(top, start=1)
    ]
    escrever_csv(saida, ("category", "revenue", "rank"), linhas_saida)
