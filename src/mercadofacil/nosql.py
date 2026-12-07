"""Estagio nosql: modelo documental de catalogo com parser/printer round-trip."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from mercadofacil.io_utils import escrever_json

ORDEM_CAMPOS_PRODUTO: tuple[str, ...] = (
    "product_id",
    "category",
    "brand",
    "price",
    "title",
)


def parse_catalog(texto_ou_dados: str | list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Converte JSON (ou lista de dicts) em documentos normalizados de catalogo.

    Normaliza product_id para int, price para float e preserva a ordem de campos:
    product_id, category, brand, price, title.
    """
    brutos = json.loads(texto_ou_dados) if isinstance(texto_ou_dados, str) else texto_ou_dados
    if not isinstance(brutos, list):
        raise ValueError("O catalogo de produtos deve ser um array JSON.")

    documentos: list[dict[str, Any]] = []
    for item in brutos:
        if not isinstance(item, dict):
            raise ValueError("Cada produto do catalogo deve ser um objeto JSON.")
        ausentes = [campo for campo in ORDEM_CAMPOS_PRODUTO if campo not in item]
        if ausentes:
            raise ValueError(f"Documento de produto sem campos obrigatorios: {ausentes}")
        documento = {
            "product_id": int(item["product_id"]),
            "category": str(item["category"]),
            "brand": str(item["brand"]),
            "price": float(item["price"]),
            "title": str(item["title"]),
        }
        documentos.append(documento)
    return documentos


def print_catalog(documentos: Iterable[dict[str, Any]]) -> str:
    """Serializa documentos normalizados preservando a ordem exata dos campos."""
    normalizados = [
        {
            "product_id": int(doc["product_id"]),
            "category": str(doc["category"]),
            "brand": str(doc["brand"]),
            "price": float(doc["price"]),
            "title": str(doc["title"]),
        }
        for doc in documentos
    ]
    return json.dumps(normalizados, ensure_ascii=False, indent=2, sort_keys=False)


class ColecaoDocumentos:
    """Colecao NoSQL orientada a documentos indexada por product_id."""

    def __init__(self) -> None:
        self._documentos: dict[int, dict[str, Any]] = {}

    def inserir_varios(self, documentos: Iterable[dict[str, Any]]) -> None:
        """Insere ou atualiza documentos na colecao usando product_id como chave."""
        for doc in documentos:
            chave = int(doc["product_id"])
            self._documentos[chave] = dict(doc)

    def buscar_por_id(self, product_id: int) -> dict[str, Any] | None:
        """Recupera um documento pelo indice primario product_id."""
        doc = self._documentos.get(int(product_id))
        return dict(doc) if doc is not None else None

    def contar_por_campo(self, campo: str) -> dict[str, int]:
        """Executa agregacao de contagem agrupada por um campo do documento."""
        contagem = Counter(str(doc[campo]) for doc in self._documentos.values())
        return {chave: int(contagem[chave]) for chave in sorted(contagem)}


def executar(entrada: Path, saida: Path) -> None:
    """Executa o estagio nosql lendo products.json e gravando catalog_query.json."""
    conteudo = entrada.read_text(encoding="utf-8")
    documentos = parse_catalog(conteudo)
    colecao = ColecaoDocumentos()
    colecao.inserir_varios(documentos)
    contagem_por_categoria = colecao.contar_por_campo("category")
    escrever_json(saida, contagem_por_categoria)
