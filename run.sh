#!/usr/bin/env bash
set -euo pipefail

# Descobre a raiz do repositorio sem alterar o diretorio atual (pwd),
# preservando caminhos relativos passados em --input e --output.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ $# -lt 1 ]]; then
  echo "Erro: informe o estagio. Uso: ./run.sh <estagio> --input <entrada> --output <saida>" >&2
  exit 1
fi

ESTAGIO="$1"
shift

case "$ESTAGIO" in
  wordcount|stream|nosql|rdd|sql|ml|nlp|dw|viz|pipeline|api)
    ;;
  *)
    echo "Erro: estagio desconhecido '$ESTAGIO'." >&2
    exit 1
    ;;
esac

INPUT_PATH=""
OUTPUT_PATH=""
PORT="8000"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --input)
      if [[ $# -lt 2 ]]; then
        echo "Erro: --input requer um valor." >&2
        exit 1
      fi
      INPUT_PATH="$2"
      shift 2
      ;;
    --input=*)
      INPUT_PATH="${1#*=}"
      shift
      ;;
    --output)
      if [[ $# -lt 2 ]]; then
        echo "Erro: --output requer um valor." >&2
        exit 1
      fi
      OUTPUT_PATH="$2"
      shift 2
      ;;
    --output=*)
      OUTPUT_PATH="${1#*=}"
      shift
      ;;
    --port)
      if [[ $# -lt 2 ]]; then
        echo "Erro: --port requer um valor." >&2
        exit 1
      fi
      PORT="$2"
      shift 2
      ;;
    --port=*)
      PORT="${1#*=}"
      shift
      ;;
    *)
      echo "Erro: argumento desconhecido '$1'." >&2
      exit 1
      ;;
  esac
done

if [[ -z "$INPUT_PATH" ]]; then
  echo "Erro: argumento obrigatorio --input ausente." >&2
  exit 1
fi

if [[ ! -e "$INPUT_PATH" ]]; then
  echo "Erro: caminho de entrada inexistente: $INPUT_PATH" >&2
  exit 1
fi

export PYTHONPATH="${SCRIPT_DIR}/src${PYTHONPATH:+:$PYTHONPATH}"
export SPARK_LOCAL_IP="${SPARK_LOCAL_IP:-127.0.0.1}"

if [[ "$ESTAGIO" == "api" ]]; then
  if [[ ! -d "$INPUT_PATH" ]]; then
    echo "Erro: o estagio 'api' exige que --input seja um diretorio existente: $INPUT_PATH" >&2
    exit 1
  fi
  if ! [[ "$PORT" =~ ^[0-9]+$ ]] || [[ "$PORT" -lt 1 || "$PORT" -gt 65535 ]]; then
    echo "Erro: porta invalida: $PORT" >&2
    exit 1
  fi
  exec python3 -m mercadofacil.cli api --input "$INPUT_PATH" --port "$PORT"
fi

if [[ -z "$OUTPUT_PATH" ]]; then
  echo "Erro: argumento obrigatorio --output ausente para o estagio '$ESTAGIO'." >&2
  exit 1
fi

exec python3 -m mercadofacil.cli "$ESTAGIO" --input "$INPUT_PATH" --output "$OUTPUT_PATH"
