#!/usr/bin/env bash
# Executa no Athena cada comando de um arquivo .sql (separados por ";") e mostra o
# resultado, o volume escaneado e o tempo de execução de cada um.
#
# Uso (Git Bash, na raiz do repositório): bash aws-lab/scripts/athena.sh aws-lab/scripts/sql/<arquivo>.sql
set -euo pipefail

# no Windows (Git Bash) o aws.exe termina as linhas com CR: remove para comparar textos
valor() { aws "$@" --output text </dev/null | tr -d '\r'; }

ARQUIVO="$1"
WORKGROUP="$(terraform -chdir=aws-lab/infra output -raw athena_workgroup)"
BANCO="$(terraform -chdir=aws-lab/infra output -raw database)"
BUCKET="$(terraform -chdir=aws-lab/infra output -raw bucket)"

# remove comentários, troca ${BUCKET} pelo bucket real e separa os comandos por ";"
sed -e 's/--.*$//' -e "s/\${BUCKET}/$BUCKET/g" "$ARQUIVO" | tr '\n' ' ' | tr ';' '\n' |
while IFS= read -r consulta; do
    [ -z "${consulta// /}" ] && continue
    echo "== $(date -u +%Y-%m-%dT%H:%M:%SZ) ${consulta:0:110}"
    ID="$(valor athena start-query-execution --work-group "$WORKGROUP" \
        --query-execution-context Database="$BANCO" \
        --query-string "$consulta" --query QueryExecutionId)"
    while true; do
        ESTADO="$(valor athena get-query-execution --query-execution-id "$ID" \
            --query QueryExecution.Status.State)"
        [ "$ESTADO" = QUEUED ] || [ "$ESTADO" = RUNNING ] || break
        sleep 2
    done
    if [ "$ESTADO" != SUCCEEDED ]; then
        aws athena get-query-execution --query-execution-id "$ID" \
            --query QueryExecution.Status.StateChangeReason --output text </dev/null
        exit 1
    fi
    aws athena get-query-execution --query-execution-id "$ID" \
        --query 'QueryExecution.Statistics.{bytes_escaneados:DataScannedInBytes,tempo_ms:EngineExecutionTimeInMillis}' \
        --output table </dev/null
    aws athena get-query-results --query-execution-id "$ID" --max-items 20 \
        --query 'ResultSet.Rows[*].Data[*].VarCharValue' --output text </dev/null
done
