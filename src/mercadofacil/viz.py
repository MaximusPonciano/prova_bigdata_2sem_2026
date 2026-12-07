"""Estagio viz: calculo de participacao percentual (pct_share) para dashboard."""

from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path

from mercadofacil.io_utils import escrever_csv, formatar_decimal_2


def executar(entrada: Path, saida: Path) -> None:
    """Le top_categories.csv e grava dashboard_dataset.csv com pct_share."""
    registros: list[tuple[str, Decimal, int]] = []
    with entrada.open("r", encoding="utf-8", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        for linha in leitor:
            registros.append(
                (
                    str(linha["category"]),
                    Decimal(str(linha["revenue"])),
                    int(linha["rank"]),
                )
            )

    registros.sort(key=lambda item: item[2])
    soma_total = sum((item[1] for item in registros), Decimal("0"))

    linhas_saida: list[tuple[str, str, int, str]] = []
    for categoria, receita, rank in registros:
        pct = float((receita / soma_total) * Decimal("100")) if soma_total > 0 else 0.0
        linhas_saida.append(
            (categoria, f"{receita:.2f}", rank, formatar_decimal_2(pct))
        )

    escrever_csv(saida, ("category", "revenue", "rank", "pct_share"), linhas_saida)
