"""Interface de linha de comando (CLI) unificada acionada pelo ./run.sh."""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Callable, Optional, Sequence

ESTAGIOS_VALIDOS: tuple[str, ...] = (
    "wordcount",
    "stream",
    "nosql",
    "rdd",
    "sql",
    "ml",
    "nlp",
    "dw",
    "viz",
    "pipeline",
    "api",
)


def construir_parser() -> argparse.ArgumentParser:
    """Cria o parser de argumentos alinhado ao contrato de ./run.sh."""
    parser = argparse.ArgumentParser(
        prog="mercadofacil",
        description="Orquestrador de estagios da plataforma de dados MercadoFacil.",
    )
    parser.add_argument(
        "estagio",
        choices=ESTAGIOS_VALIDOS,
        help="Nome do estagio a executar.",
    )
    parser.add_argument(
        "--input",
        dest="entrada",
        required=True,
        type=Path,
        help="Caminho de entrada (arquivo ou diretorio conforme o estagio).",
    )
    parser.add_argument(
        "--output",
        dest="saida",
        default=None,
        type=Path,
        help="Caminho do arquivo de saida (obrigatorio exceto para 'api').",
    )
    parser.add_argument(
        "--port",
        dest="porta",
        default=8000,
        type=int,
        help="Porta HTTP do estagio 'api' (padrao: 8000).",
    )
    return parser


def _carregar_executor(estagio: str) -> Optional[Callable[..., None]]:
    """Importa dinamicamente a funcao 'executar' do modulo do estagio."""
    try:
        modulo = importlib.import_module(f"mercadofacil.{estagio}")
    except ModuleNotFoundError as erro:
        if erro.name == f"mercadofacil.{estagio}":
            return None
        raise
    executor = getattr(modulo, "executar", None)
    return executor if callable(executor) else None


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Ponto de entrada principal da CLI; retorna 0 em sucesso e != 0 em erro."""
    parser = construir_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        codigo = exc.code if isinstance(exc.code, int) else 1
        return codigo

    entrada: Path = args.entrada
    if not entrada.exists():
        print(f"Erro: entrada inexistente: {entrada}", file=sys.stderr)
        return 1

    if args.estagio == "api":
        if not entrada.is_dir():
            print(
                f"Erro: o estagio 'api' exige um diretorio em --input: {entrada}",
                file=sys.stderr,
            )
            return 1
        if args.porta < 1 or args.porta > 65535:
            print(f"Erro: porta invalida: {args.porta}", file=sys.stderr)
            return 1
    elif args.saida is None:
        print(
            f"Erro: --output e obrigatorio para o estagio '{args.estagio}'.",
            file=sys.stderr,
        )
        return 1

    executor = _carregar_executor(args.estagio)
    if executor is None:
        print(
            f"Erro: estagio '{args.estagio}' ainda nao implementado.",
            file=sys.stderr,
        )
        return 1

    try:
        if args.estagio == "api":
            executor(entrada, args.porta)
        else:
            executor(entrada, args.saida)
    except Exception as erro:  # noqa: BLE001 - falha controlada com exit code != 0
        print(f"Erro ao executar estagio '{args.estagio}': {erro}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
