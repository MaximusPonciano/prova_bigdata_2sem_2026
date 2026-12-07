"""Testes do Bloco 3.1: wordcount, nosql (com round-trip), ml e nlp."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from hypothesis import given, strategies as st

from mercadofacil import ml, nlp, nosql, wordcount

AMOSTRA = Path(__file__).resolve().parent.parent / "data" / "amostra"


def test_wordcount_case_sensitive_e_desempate(tmp_path: Path) -> None:
    """Valida tokenizacao case-sensitive e ordenacao (-count, word)."""
    entrada = tmp_path / "titles.txt"
    entrada.write_text("Casa casa beta alfa\nalfa beta\n", encoding="utf-8")
    saida = tmp_path / "wordcount.csv"

    wordcount.executar(entrada, saida)

    linhas = saida.read_text(encoding="utf-8").splitlines()
    assert linhas == [
        "word,count",
        "alfa,2",
        "beta,2",
        "Casa,1",
        "casa,1",
    ]
    assert b"\r" not in saida.read_bytes()


def test_wordcount_sobre_amostra(tmp_path: Path) -> None:
    """Valida contagem total de 30 tokens e 14 palavras unicas na amostra."""
    saida = tmp_path / "wordcount.csv"
    wordcount.executar(AMOSTRA / "titles.txt", saida)

    with saida.open("r", encoding="utf-8") as arq:
        linhas = list(csv.DictReader(arq))

    assert len(linhas) == 14
    assert sum(int(item["count"]) for item in linhas) == 30
    assert linhas[0] == {"word": "premium", "count": "4"}
    assert linhas[1] == {"word": "umbrella", "count": "4"}


def test_nosql_agregacao_sobre_amostra(tmp_path: Path) -> None:
    """Valida contagem documental por categoria com chaves ordenadas."""
    saida = tmp_path / "catalog_query.json"
    nosql.executar(AMOSTRA / "products.json", saida)

    dados = json.loads(saida.read_text(encoding="utf-8"))
    assert dados == {"eletronicos": 4, "livros": 3, "moda": 3}
    assert list(dados.keys()) == sorted(dados.keys())


def test_nosql_round_trip_amostra_e_normalizacao() -> None:
    """Prova parse(print(parse(x))) == parse(x) e ordem exata dos campos."""
    bruto = (AMOSTRA / "products.json").read_text(encoding="utf-8")
    parsed_1 = nosql.parse_catalog(bruto)
    printed = nosql.print_catalog(parsed_1)
    parsed_2 = nosql.parse_catalog(printed)

    assert parsed_2 == parsed_1
    for doc in parsed_2:
        assert tuple(doc.keys()) == nosql.ORDEM_CAMPOS_PRODUTO
        assert isinstance(doc["product_id"], int)
        assert isinstance(doc["price"], float)

    # Normalizacao com strings numericas e campos fora de ordem
    desordenado = json.dumps(
        [
            {
                "title": "fone x",
                "price": "99.5",
                "brand": "acme",
                "category": "eletronicos",
                "product_id": "2050",
            }
        ]
    )
    p1 = nosql.parse_catalog(desordenado)
    p2 = nosql.parse_catalog(nosql.print_catalog(p1))
    assert p1 == p2
    assert tuple(p2[0].keys()) == nosql.ORDEM_CAMPOS_PRODUTO
    assert p2[0]["product_id"] == 2050
    assert p2[0]["price"] == 99.5


@given(
    st.lists(
        st.fixed_dictionaries(
            {
                "product_id": st.integers(min_value=1, max_value=999_999),
                "category": st.sampled_from(["eletronicos", "livros", "casa", "esporte", "moda"]),
                "brand": st.sampled_from(["acme", "globex", "initech", "umbrella", "soylent"]),
                "price": st.floats(min_value=0.01, max_value=10_000.0, allow_nan=False, allow_infinity=False),
                "title": st.text(min_size=1, max_size=40),
            }
        ),
        min_size=0,
        max_size=15,
    )
)
def test_nosql_propriedade_round_trip_hypothesis(catalogo: list[dict[str, object]]) -> None:
    """Propriedade formal parse(print(parse(x))) == parse(x) via Hypothesis."""
    texto_inicial = json.dumps(catalogo)
    primeiro = nosql.parse_catalog(texto_inicial)
    impresso = nosql.print_catalog(primeiro)
    segundo = nosql.parse_catalog(impresso)

    assert segundo == primeiro
    for doc in segundo:
        assert tuple(doc.keys()) == nosql.ORDEM_CAMPOS_PRODUTO


def test_ml_sobre_amostra_sem_leakage(tmp_path: Path) -> None:
    """Valida acuracia deterministica com 4 casas e exclusao de event_type_idx."""
    assert "event_type_idx" not in ml.COLUNAS_FEATURES
    assert ml.COLUNAS_FEATURES == ["price", "price_ratio", "user_bucket"]

    saida = tmp_path / "ml_metrics.json"
    ml.executar(AMOSTRA / "features.parquet", saida)

    dados = json.loads(saida.read_text(encoding="utf-8"))
    assert set(dados.keys()) == {"accuracy"}
    assert isinstance(dados["accuracy"], float)
    assert 0.0 <= dados["accuracy"] <= 1.0
    assert dados["accuracy"] == round(dados["accuracy"], 4)


def test_nlp_lexico_empate_e_amostra(tmp_path: Path) -> None:
    """Valida contagem de tokens, empate -> neu e classificacao na amostra."""
    assert nlp.classificar_sentimento("produto ok sem adjetivos") == (4, "neu")
    assert nlp.classificar_sentimento("excelente mas quebrou") == (3, "neu")
    assert nlp.classificar_sentimento("excelente perfeito") == (2, "pos")
    assert nlp.classificar_sentimento("ruim defeito") == (2, "neg")

    saida = tmp_path / "sentiment.csv"
    nlp.executar(AMOSTRA / "reviews.jsonl", saida)

    with saida.open("r", encoding="utf-8") as arq:
        linhas = list(csv.DictReader(arq))

    assert len(linhas) == 15
    assert [r["review_id"] for r in linhas] == sorted(r["review_id"] for r in linhas)
    contagens = {"pos": 0, "neg": 0, "neu": 0}
    for reg in linhas:
        contagens[reg["sentiment"]] += 1
        assert int(reg["tokens"]) > 0
    assert contagens == {"pos": 2, "neg": 10, "neu": 3}
