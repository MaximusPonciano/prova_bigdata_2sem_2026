#!/usr/bin/env bash
set -euo pipefail

# Dispara o Glue Job 4.0, aguarda ate SUCCEEDED e executa o Glue Crawler sobre gold/.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
INFRA_DIR="$REPO_ROOT/aws-lab/infra"

JOB_NAME="$(terraform -chdir="$INFRA_DIR" output -raw glue_job_name)"
CRAWLER_NAME="$(terraform -chdir="$INFRA_DIR" output -raw glue_crawler_name)"

echo "Iniciando Glue Job: $JOB_NAME ($(date -u '+%Y-%m-%dT%H:%M:%SZ'))"
RUN_ID="$(aws glue start-job-run --job-name "$JOB_NAME" --query 'JobRunId' --output text)"
echo "JobRunId: $RUN_ID"

while true; do
  ESTADO="$(aws glue get-job-run --job-name "$JOB_NAME" --run-id "$RUN_ID" --query 'JobRun.JobRunState' --output text)"
  DURACAO="$(aws glue get-job-run --job-name "$JOB_NAME" --run-id "$RUN_ID" --query 'JobRun.ExecutionTime' --output text)"
  echo "[$(date -u '+%H:%M:%SZ')] Estado=$ESTADO | ExecutionTime=${DURACAO}s"
  case "$ESTADO" in
    SUCCEEDED)
      break
      ;;
    FAILED|TIMEOUT|STOPPED|ERROR)
      aws glue get-job-run --job-name "$JOB_NAME" --run-id "$RUN_ID" --query 'JobRun.ErrorMessage' --output text >&2
      exit 1
      ;;
  esac
  sleep 15
done

echo "Iniciando Glue Crawler: $CRAWLER_NAME ($(date -u '+%Y-%m-%dT%H:%M:%SZ'))"
aws glue start-crawler --name "$CRAWLER_NAME"

while true; do
  C_ESTADO="$(aws glue get-crawler --name "$CRAWLER_NAME" --query 'Crawler.State' --output text)"
  echo "[$(date -u '+%H:%M:%SZ')] Crawler State=$C_ESTADO"
  if [[ "$C_ESTADO" == "READY" ]]; then
    break
  fi
  sleep 10
done

echo "Job e Crawler concluidos com sucesso!"
