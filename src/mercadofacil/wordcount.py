"""Estagio wordcount: contagem de tokens via paradigma MapReduce explicito."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Iterable, Iterator

from mercadofacil.io_utils import escrever_csv


def mapper(linhas: Iterable[str]) -> Iterator[tuple[str, int]]:
    """Fase Map: emite pares (palavra, 1) usando str.split() case-sensitive."""
    for linha in linhas:
        for palavra in linha.split():
            yield (palavra, 1)


def shuffle_and_group(
    pares: Iterable[tuple[str, int]],
) -> dict[str, list[int]]:
    """Fase Shuffle/Group: agrupa todas as ocorrencias de cada chave."""
    agrupado: dict[str, list[int]] = defaultdict(list)
    for palavra, contagem in pares:
        agrupado[palavra].append(contagem)
    return dict(agrupado)


def reducer(agrupado: dict[str, list[int]]) -> list[tuple[str, int]]:
    """Fase Reduce: soma as contagens por chave e ordena por (-count, word)."""
    totais = [(palavra, sum(valores)) for palavra, valores in agrupado.items()]
    return sorted(totais, key=lambda item: (-item[1], item[0]))


def executar(entrada: Path, saida: Path) -> None:
    """Executa o estagio wordcount lendo titles.txt e gravando wordcount.csv."""
    with entrada.open("r", encoding="utf-8") as arquivo:
        pares = mapper(arquivo)
        agrupado = shuffle_and_group(pares)
    resultado = reducer(agrupado)
    escrever_csv(saida, ("word", "count"), resultado)
