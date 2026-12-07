#!/usr/bin/env bash
set -euo pipefail

# Esvazia completamente o bucket S3 do Data Lake e executa terraform destroy ao fim da sessao.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
INFRA_DIR="$REPO_ROOT/aws-lab/infra"

echo "Iniciando encerramento da sessao AWS ($(date -u '+%Y-%m-%dT%H:%M:%SZ'))"

if BUCKET_NAME="$(terraform -chdir="$INFRA_DIR" output -raw bucket_name 2>/dev/null)" && [[ -n "$BUCKET_NAME" ]]; then
  echo "Esvaziando bucket s3://$BUCKET_NAME/ ..."
  aws s3 rm "s3://$BUCKET_NAME/" --recursive || true
fi

echo "Executando terraform destroy ..."
terraform -chdir="$INFRA_DIR" destroy -auto-approve

echo "Recursos destruidos com sucesso ($(date -u '+%Y-%m-%dT%H:%M:%SZ'))."
