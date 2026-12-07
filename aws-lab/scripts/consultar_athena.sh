#!/usr/bin/env bash
set -euo pipefail

# Executa consultas no Amazon Athena sobre a camada gold e mede bytes escaneados e tempo
# comparando eventos_sem_particao vs eventos_por_mes (organização física).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
INFRA_DIR="$REPO_ROOT/aws-lab/infra"

DB_NAME="$(terraform -chdir="$INFRA_DIR" output -raw glue_database_name)"
ATHENA_OUT="$(terraform -chdir="$INFRA_DIR" output -raw athena_output_uri)"
MES="${1:-2024-02}"

rodar_query() {
  local titulo="$1"
  local sql="$2"
  echo ""
  echo "============================================================"
  echo "Consulta: $titulo ($(date -u '+%Y-%m-%dT%H:%M:%SZ'))"
  echo "SQL: $sql"

  local qid
  qid="$(aws athena start-query-execution \
    --query-string "$sql" \
    --query-execution-context "Database=$DB_NAME" \
    --result-configuration "OutputLocation=$ATHENA_OUT" \
    --query 'QueryExecutionId' \
    --output text)"

  while true; do
    local estado
    estado="$(aws athena get-query-execution --query-execution-id "$qid" --query 'QueryExecution.Status.State' --output text)"
    case "$estado" in
      SUCCEEDED)
        break
        ;;
      FAILED|CANCELLED)
        aws athena get-query-execution --query-execution-id "$qid" --query 'QueryExecution.Status.StateChangeReason' --output text >&2
        exit 1
        ;;
    esac
    sleep 2
  done

  aws athena get-query-execution --query-execution-id "$qid" \
    --query 'QueryExecution.Statistics.{DataScannedInBytes:DataScannedInBytes,EngineExecutionTimeInMillis:EngineExecutionTimeInMillis}' \
    --output table

  aws athena get-query-results --query-execution-id "$qid" \
    --query 'ResultSet.Rows[*].Data[*].VarCharValue' \
    --output table
}

rodar_query "1. Receita por categoria (gold)" \
  "SELECT category, revenue, qtd_compras FROM receita_por_categoria ORDER BY category ASC;"

rodar_query "2. Funil por categoria no mes $MES (gold)" \
  "SELECT ano_mes, category, qtd_views, qtd_add_to_cart, qtd_purchases, receita_total, taxa_conversao_pct FROM funil_categoria_mes WHERE ano_mes = '$MES' ORDER BY category ASC;"

rodar_query "3A. Comparacao fisica: eventos_sem_particao (filtro ano_mes='$MES')" \
  "SELECT category, COUNT(*) AS qtd_eventos, ROUND(SUM(CASE WHEN event_type = 'purchase' THEN price ELSE 0 END), 2) AS receita FROM eventos_sem_particao WHERE ano_mes = '$MES' GROUP BY category ORDER BY category ASC;"

rodar_query "3B. Comparacao fisica: eventos_por_mes (filtro ano_mes='$MES')" \
  "SELECT category, COUNT(*) AS qtd_eventos, ROUND(SUM(CASE WHEN event_type = 'purchase' THEN price ELSE 0 END), 2) AS receita FROM eventos_por_mes WHERE ano_mes = '$MES' GROUP BY category ORDER BY category ASC;"
