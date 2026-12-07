"""Estagio nlp: tokenizacao e analise de sentimento por lexico fixo."""

from __future__ import annotations

import json
from pathlib import Path

from mercadofacil.io_utils import escrever_csv

TERMOS_POSITIVOS: frozenset[str] = frozenset(
    {
        "excelente",
        "adorei",
        "recomendo",
        "otima",
        "rapida",
        "satisfeito",
        "perfeito",
        "funcionou",
        "bem",
        "gostei",
        "muito",
        "bastante",
        "super",
        "qualidade",
    }
)

TERMOS_NEGATIVOS: frozenset[str] = frozenset(
    {
        "pessimo",
        "quebrou",
        "nao",
        "ruim",
        "defeito",
        "horrivel",
        "decepcionado",
        "fraco",
        "perda",
    }
)


def classificar_sentimento(texto: str) -> tuple[int, str]:
    """Conta tokens separados por espaco e classifica em pos, neg ou neu."""
    tokens = texto.split()
    positivos = sum(1 for tok in tokens if tok.lower() in TERMOS_POSITIVOS)
    negativos = sum(1 for tok in tokens if tok.lower() in TERMOS_NEGATIVOS)

    if positivos > negativos:
        sentimento = "pos"
    elif negativos > positivos:
        sentimento = "neg"
    else:
        sentimento = "neu"
    return len(tokens), sentimento


def executar(entrada: Path, saida: Path) -> None:
    """Executa o estagio nlp lendo reviews.jsonl e gravando sentiment.csv."""
    registros: list[tuple[str, int, str]] = []
    with entrada.open("r", encoding="utf-8") as arquivo:
        for linha in arquivo:
            linha = linha.strip()
            if not linha:
                continue
            item = json.loads(linha)
            review_id = str(item["review_id"])
            qtd_tokens, sentimento = classificar_sentimento(str(item["text"]))
            registros.append((review_id, qtd_tokens, sentimento))

    registros.sort(key=lambda reg: reg[0])
    escrever_csv(saida, ("review_id", "tokens", "sentiment"), registros)
