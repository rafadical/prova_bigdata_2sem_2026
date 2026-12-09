#!/usr/bin/env bash
# Inicia o Glue Job, espera o estado final e, se SUCCEEDED, roda o crawler da gold.
#
# Uso (Git Bash, na raiz do repositório): bash aws-lab/scripts/rodar_job.sh
set -euo pipefail

# no Windows (Git Bash) o aws.exe termina as linhas com CR: remove para comparar textos
valor() { aws "$@" --output text </dev/null | tr -d '\r'; }

JOB="$(terraform -chdir=aws-lab/infra output -raw glue_job)"
CRAWLER="$(terraform -chdir=aws-lab/infra output -raw crawler)"

RUN_ID="$(valor glue start-job-run --job-name "$JOB" --query JobRunId)"
echo "$(date -u +%H:%M:%S) job $JOB iniciado: $RUN_ID"
while true; do
    ESTADO="$(valor glue get-job-run --job-name "$JOB" --run-id "$RUN_ID" --query JobRun.JobRunState)"
    echo "$(date -u +%H:%M:%S) $ESTADO"
    case "$ESTADO" in
        SUCCEEDED) break ;;
        FAILED|ERROR|TIMEOUT|STOPPED)
            aws glue get-job-run --job-name "$JOB" --run-id "$RUN_ID" --query JobRun.ErrorMessage --output text
            exit 1 ;;
    esac
    sleep 30
done
aws glue get-job-run --job-name "$JOB" --run-id "$RUN_ID" \
    --query 'JobRun.{estado:JobRunState,segundos:ExecutionTime,dpus:MaxCapacity,workers:NumberOfWorkers,tipo:WorkerType}' \
    --output table

aws glue start-crawler --name "$CRAWLER"
echo "$(date -u +%H:%M:%S) crawler $CRAWLER iniciado"
sleep 20
while [ "$(valor glue get-crawler --name "$CRAWLER" --query Crawler.State)" != "READY" ]; do
    sleep 15
done
aws glue get-crawler --name "$CRAWLER" --query 'Crawler.LastCrawl.Status' --output text
aws glue get-tables --database-name "$(terraform -chdir=aws-lab/infra output -raw database)" \
    --query 'TableList[].Name' --output text
