#!/usr/bin/env bash
set -euo pipefail

# Gera o dataset em escala (ou volume reduzido para smoke test) localmente em aws-lab/data/escala.
# Uso:
#   ./aws-lab/scripts/gerar_escala.sh              # 5.000.000 eventos (padrao)
#   ./aws-lab/scripts/gerar_escala.sh 50000        # volume reduzido para teste inicial

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
VOLUME="${1:-5000000}"
SAIDA="$REPO_ROOT/aws-lab/data/escala"

PYTHON_BIN="$(command -v python3 || command -v python)"
if [[ -z "$PYTHON_BIN" ]]; then
  echo "Erro: Python nao encontrado no PATH." >&2
  exit 1
fi

mkdir -p "$SAIDA"
echo "Gerando dataset em escala (volume=$VOLUME, seed=42) em $SAIDA ..."
"$PYTHON_BIN" "$REPO_ROOT/gerar_dados.py" \
  --modo escala \
  --seed 42 \
  --volume "$VOLUME" \
  --saida "$SAIDA"

ls -lh "$SAIDA"
