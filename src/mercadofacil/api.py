"""Estagio api: servico HTTP concorrente somente leitura dos resultados locais."""

from __future__ import annotations

import csv
import json
import signal
import threading
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from mercadofacil.io_utils import formatar_decimal_2

ARQUIVOS_OBRIGATORIOS: tuple[str, ...] = (
    "revenue_by_category.csv",
    "top_categories.csv",
    "dashboard_dataset.csv",
    "pipeline_summary.json",
)


@dataclass(frozen=True)
class EstadoAPI:
    """Snapshot imutavel em memoria dos artefatos carregados na inicializacao."""

    receitas_ordenadas: tuple[dict[str, str], ...]
    receitas_por_categoria: dict[str, dict[str, str]]
    top_categorias: tuple[dict[str, Any], ...]
    resumo: dict[str, Any]


def carregar_estado_api(diretorio: Path) -> EstadoAPI:
    """Le os 4 arquivos consolidados em modo somente leitura na inicializacao."""
    ausentes = [
        nome for nome in ARQUIVOS_OBRIGATORIOS if not (diretorio / nome).is_file()
    ]
    if ausentes:
        raise FileNotFoundError(
            f"Arquivos obrigatorios ausentes em '{diretorio}': {', '.join(ausentes)}"
        )

    # Valida leitura de top_categories.csv conforme contrato de inicializacao.
    with (diretorio / "top_categories.csv").open("r", encoding="utf-8", newline="") as arq:
        list(csv.DictReader(arq))

    receitas_lista: list[dict[str, str]] = []
    with (diretorio / "revenue_by_category.csv").open("r", encoding="utf-8", newline="") as arq:
        for linha in csv.DictReader(arq):
            receitas_lista.append(
                {
                    "category": str(linha["category"]),
                    "revenue": formatar_decimal_2(float(linha["revenue"])),
                }
            )
    receitas_lista.sort(key=lambda item: item["category"])
    receitas_mapa = {item["category"]: item for item in receitas_lista}

    top_lista: list[dict[str, Any]] = []
    with (diretorio / "dashboard_dataset.csv").open("r", encoding="utf-8", newline="") as arq:
        for linha in csv.DictReader(arq):
            top_lista.append(
                {
                    "category": str(linha["category"]),
                    "pct_share": formatar_decimal_2(float(linha["pct_share"])),
                    "rank": int(linha["rank"]),
                    "revenue": formatar_decimal_2(float(linha["revenue"])),
                }
            )
    top_lista.sort(key=lambda item: int(item["rank"]))

    resumo = json.loads(
        (diretorio / "pipeline_summary.json").read_text(encoding="utf-8")
    )

    return EstadoAPI(
        receitas_ordenadas=tuple(receitas_lista),
        receitas_por_categoria=receitas_mapa,
        top_categorias=tuple(top_lista),
        resumo=resumo,
    )


def _rota_conhecida(caminho: str) -> bool:
    """Indica se o caminho corresponde a um endpoint valido da API."""
    if caminho in ("/health", "/receita-por-categoria", "/top-categorias", "/resumo"):
        return True
    if caminho.startswith("/receita-por-categoria/"):
        sufixo = caminho[len("/receita-por-categoria/") :]
        return bool(sufixo) and "/" not in sufixo
    return False


class ServidorAPIMercadoFacil(ThreadingHTTPServer):
    """Servidor HTTP multithread com reutilizacao de porta e encerramento limpo."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        endereco: tuple[str, int],
        estado: EstadoAPI,
    ) -> None:
        self.estado = estado
        super().__init__(endereco, ManipuladorAPI)


class ManipuladorAPI(BaseHTTPRequestHandler):
    """Manipulador HTTP somente leitura com respostas JSON UTF-8 ordenadas."""

    server: ServidorAPIMercadoFacil

    def _enviar_json(
        self,
        status: int,
        payload: Any,
        cabecalhos_extras: dict[str, str] | None = None,
        enviar_corpo: bool = True,
    ) -> None:
        corpo = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        if cabecalhos_extras:
            for chave, valor in cabecalhos_extras.items():
                self.send_header(chave, valor)
        self.end_headers()
        if enviar_corpo:
            self.wfile.write(corpo)

    def _tratar_metodo_nao_permitido(self, enviar_corpo: bool = True) -> None:
        caminho = urlsplit(self.path).path
        if _rota_conhecida(caminho):
            self._enviar_json(
                HTTPStatus.METHOD_NOT_ALLOWED,
                {"erro": f"Metodo {self.command} nao permitido para '{caminho}'."},
                cabecalhos_extras={"Allow": "GET"},
                enviar_corpo=enviar_corpo,
            )
        else:
            self._enviar_json(
                HTTPStatus.NOT_FOUND,
                {"erro": f"Rota '{caminho}' nao encontrada."},
                enviar_corpo=enviar_corpo,
            )

    def do_GET(self) -> None:  # noqa: N802 - convencao de BaseHTTPRequestHandler
        """Roteia os 5 endpoints GET da plataforma MercadoFacil."""
        caminho = urlsplit(self.path).path
        estado = self.server.estado

        if caminho == "/health":
            self._enviar_json(HTTPStatus.OK, {"status": "ok"})
            return

        if caminho == "/receita-por-categoria":
            self._enviar_json(HTTPStatus.OK, list(estado.receitas_ordenadas))
            return

        if caminho.startswith("/receita-por-categoria/"):
            sufixo = caminho[len("/receita-por-categoria/") :]
            if not sufixo or "/" in sufixo:
                self._enviar_json(
                    HTTPStatus.NOT_FOUND,
                    {"erro": f"Rota '{caminho}' nao encontrada."},
                )
                return
            categoria = unquote(sufixo)
            item = estado.receitas_por_categoria.get(categoria)
            if item is None:
                self._enviar_json(
                    HTTPStatus.NOT_FOUND,
                    {"erro": f"Categoria '{categoria}' nao encontrada."},
                )
                return
            self._enviar_json(HTTPStatus.OK, item)
            return

        if caminho == "/top-categorias":
            self._enviar_json(HTTPStatus.OK, list(estado.top_categorias))
            return

        if caminho == "/resumo":
            self._enviar_json(HTTPStatus.OK, estado.resumo)
            return

        self._enviar_json(
            HTTPStatus.NOT_FOUND,
            {"erro": f"Rota '{caminho}' nao encontrada."},
        )

    def do_POST(self) -> None:  # noqa: N802
        self._tratar_metodo_nao_permitido()

    def do_PUT(self) -> None:  # noqa: N802
        self._tratar_metodo_nao_permitido()

    def do_DELETE(self) -> None:  # noqa: N802
        self._tratar_metodo_nao_permitido()

    def do_PATCH(self) -> None:  # noqa: N802
        self._tratar_metodo_nao_permitido()

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._tratar_metodo_nao_permitido()

    def do_HEAD(self) -> None:  # noqa: N802
        self._tratar_metodo_nao_permitido(enviar_corpo=False)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        """Suprime logs de acesso por requisicao para manter saida limpa."""


def criar_servidor_http(
    diretorio: Path,
    porta: int = 8000,
    host: str = "0.0.0.0",
) -> ServidorAPIMercadoFacil:
    """Instancia o servidor HTTP concorrente pronto para atender requisicoes."""
    estado = carregar_estado_api(diretorio)
    return ServidorAPIMercadoFacil((host, porta), estado)


def executar(entrada: Path, porta: int = 8000) -> None:
    """Sobe o servico HTTP em primeiro plano em 0.0.0.0:<porta> ate encerramento."""
    servidor = criar_servidor_http(entrada, porta=porta, host="0.0.0.0")

    def _encerrar(_signum: int, _frame: Any) -> None:
        threading.Thread(target=servidor.shutdown, daemon=True).start()

    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, _encerrar)
        signal.signal(signal.SIGTERM, _encerrar)

    try:
        servidor.serve_forever()
    finally:
        servidor.server_close()
