#!/usr/bin/env bash
set -euo pipefail

# Envia os arquivos locais de aws-lab/data/escala/ para a camada raw/ no S3 sem alteracao.
# Uso: ./aws-lab/scripts/enviar.sh [diretorio_local]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
INFRA_DIR="$REPO_ROOT/aws-lab/infra"
ORIGEM="${1:-$REPO_ROOT/aws-lab/data/escala}"

if [[ ! -d "$ORIGEM" ]]; then
  echo "Erro: diretorio de dados nao encontrado: $ORIGEM" >&2
  exit 1
fi

S3_RAW_URI="$(terraform -chdir="$INFRA_DIR" output -raw s3_raw_uri)"
echo "Sincronizando $ORIGEM -> $S3_RAW_URI ..."
aws s3 sync "$ORIGEM" "$S3_RAW_URI" --only-show-errors

echo "Resumo dos objetos em $S3_RAW_URI:"
date -u "+%Y-%m-%dT%H:%M:%SZ"
aws s3 ls "$S3_RAW_URI" --recursive --human-readable --summarize
