"""Testes do Bloco 3.3: dw, viz, pipeline integrado e api HTTP concorrente."""

from __future__ import annotations

import csv
import json
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from mercadofacil import api, dw, pipeline, spark_utils, sql, viz

AMOSTRA = Path(__file__).resolve().parent.parent / "data" / "amostra"


def _requisitar(url: str, metodo: str = "GET") -> tuple[int, dict[str, Any] | list[Any], str]:
    """Executa requisicao HTTP e retorna (status, json_decodificado, texto_bruto)."""
    req = urllib.request.Request(url, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            bruto = resp.read().decode("utf-8")
            return resp.status, json.loads(bruto), bruto
    except urllib.error.HTTPError as erro:
        bruto = erro.read().decode("utf-8")
        return erro.code, json.loads(bruto), bruto


def test_dw_top5_e_desempate_por_categoria(tmp_path: Path) -> None:
    """Valida limite top 5 e desempate por category crescente."""
    entrada = tmp_path / "revenue_by_category.csv"
    entrada.write_text(
        "\n".join(
            [
                "category,revenue",
                "moda,200.00",
                "casa,200.00",
                "eletronicos,500.00",
                "livros,300.00",
                "esporte,100.00",
                "brinquedos,50.00",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    saida = tmp_path / "top_categories.csv"
    dw.executar(entrada, saida)

    linhas = saida.read_text(encoding="utf-8").splitlines()
    assert linhas == [
        "category,revenue,rank",
        "eletronicos,500.00,1",
        "livros,300.00,2",
        "casa,200.00,3",
        "moda,200.00,4",
        "esporte,100.00,5",
    ]


def test_viz_pct_share_sobre_soma_do_arquivo_de_entrada(tmp_path: Path) -> None:
    """Confirma calculo de pct_share com base apenas nas linhas de top_categories.csv."""
    entrada = tmp_path / "top_categories.csv"
    entrada.write_text(
        "\n".join(
            [
                "category,revenue,rank",
                "livros,885.52,1",
                "eletronicos,679.58,2",
                "moda,251.16,3",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    saida = tmp_path / "dashboard_dataset.csv"
    viz.executar(entrada, saida)

    with saida.open("r", encoding="utf-8") as arq:
        linhas = list(csv.DictReader(arq))

    assert linhas == [
        {"category": "livros", "revenue": "885.52", "rank": "1", "pct_share": "48.76"},
        {"category": "eletronicos", "revenue": "679.58", "rank": "2", "pct_share": "37.42"},
        {"category": "moda", "revenue": "251.16", "rank": "3", "pct_share": "13.83"},
    ]


@pytest.fixture(scope="module")
def diretorio_saidas_amostra(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Gera os 4 artefatos consolidados sobre data/amostra para testes de pipeline e API."""
    dir_out = tmp_path_factory.mktemp("saidas_api")
    sessao = spark_utils.criar_sessao_spark("mercadofacil-testes-bloco3")
    try:
        arq_sql = dir_out / "revenue_by_category.csv"
        arq_dw = dir_out / "top_categories.csv"
        arq_viz = dir_out / "dashboard_dataset.csv"
        arq_pipe = dir_out / "pipeline_summary.json"

        sql.executar(AMOSTRA, arq_sql, spark=sessao)
        dw.executar(arq_sql, arq_dw)
        viz.executar(arq_dw, arq_viz)
        pipeline.executar(AMOSTRA, arq_pipe, spark=sessao)
    finally:
        sessao.stop()
    return dir_out


def test_pipeline_summary_chaves_e_valores_amostra(diretorio_saidas_amostra: Path) -> None:
    """Valida as 7 chaves obrigatorias, ordenacao e tipos de pipeline_summary.json."""
    resumo = json.loads(
        (diretorio_saidas_amostra / "pipeline_summary.json").read_text(encoding="utf-8")
    )

    chaves_esperadas = [
        "categorias_ranqueadas",
        "event_counts",
        "ml_accuracy",
        "products_por_categoria",
        "sentiment_counts",
        "top_category",
        "usuarios_com_receita",
    ]
    assert list(resumo.keys()) == chaves_esperadas
    assert resumo["categorias_ranqueadas"] == ["livros", "eletronicos", "moda"]
    assert resumo["top_category"] == "livros"
    assert resumo["event_counts"] == {"add_to_cart": 14, "purchase": 6, "view": 40}
    assert resumo["products_por_categoria"] == {"eletronicos": 4, "livros": 3, "moda": 3}
    assert resumo["sentiment_counts"] == {"neg": 10, "neu": 3, "pos": 2}
    assert isinstance(resumo["ml_accuracy"], float)
    assert isinstance(resumo["usuarios_com_receita"], int) and resumo["usuarios_com_receita"] > 0


def test_api_todos_endpoints_erros_e_concorrencia(diretorio_saidas_amostra: Path) -> None:
    """Valida os 5 endpoints, erros 404/405, chaves ordenadas e requisicoes concorrentes."""
    servidor = api.criar_servidor_http(diretorio_saidas_amostra, porta=0, host="127.0.0.1")
    porta = servidor.server_address[1]
    thread = threading.Thread(target=servidor.serve_forever, daemon=True)
    thread.start()

    base = f"http://127.0.0.1:{porta}"
    try:
        # 1. GET /health
        status, body, _ = _requisitar(f"{base}/health")
        assert status == 200
        assert body == {"status": "ok"}

        # 2. GET /receita-por-categoria
        status, body, _ = _requisitar(f"{base}/receita-por-categoria")
        assert status == 200
        assert body == [
            {"category": "eletronicos", "revenue": "679.58"},
            {"category": "livros", "revenue": "885.52"},
            {"category": "moda", "revenue": "251.16"},
        ]

        # 3. GET /receita-por-categoria/{categoria} (existente e inexistente)
        status, body, _ = _requisitar(f"{base}/receita-por-categoria/livros")
        assert status == 200
        assert body == {"category": "livros", "revenue": "885.52"}

        status, body, _ = _requisitar(f"{base}/receita-por-categoria/inexistente")
        assert status == 404
        assert "erro" in body and isinstance(body["erro"], str)

        # 4. GET /top-categorias (rank inteiro; revenue e pct_share strings 2 casas)
        status, body, bruto = _requisitar(f"{base}/top-categorias")
        assert status == 200
        assert isinstance(body, list) and len(body) == 3
        assert body[0] == {
            "category": "livros",
            "pct_share": "48.76",
            "rank": 1,
            "revenue": "885.52",
        }
        assert isinstance(body[0]["rank"], int)
        assert isinstance(body[0]["revenue"], str)
        assert isinstance(body[0]["pct_share"], str)
        # Verifica ordenacao de chaves no JSON serializado
        assert '"category"' in bruto and bruto.index('"category"') < bruto.index('"pct_share"')

        # 5. GET /resumo
        status, body, _ = _requisitar(f"{base}/resumo")
        assert status == 200
        assert body["top_category"] == "livros"
        assert set(body["sentiment_counts"].keys()) == {"neg", "neu", "pos"}

        # 6. Erros 404 (rota inexistente) e 405 (metodo nao permitido)
        status, body, _ = _requisitar(f"{base}/nao-existe")
        assert status == 404
        assert "erro" in body

        for metodo in ("POST", "PUT", "DELETE", "PATCH"):
            status, body, _ = _requisitar(f"{base}/health", metodo=metodo)
            assert status == 405
            assert "erro" in body

        # 7. Teste de concorrencia (20 requisicoes simultaneas em 8 threads)
        rotas = [
            f"{base}/health",
            f"{base}/receita-por-categoria",
            f"{base}/receita-por-categoria/eletronicos",
            f"{base}/top-categorias",
            f"{base}/resumo",
        ] * 4
        with ThreadPoolExecutor(max_workers=8) as pool:
            respostas = list(pool.map(_requisitar, rotas))
        assert all(st == 200 for st, _, _ in respostas)
    finally:
        servidor.shutdown()
        servidor.server_close()
        thread.join(timeout=5)
