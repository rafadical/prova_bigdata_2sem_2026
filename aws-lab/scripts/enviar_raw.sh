#!/usr/bin/env bash
# Envia o dataset em escala, sem alteração, para s3://<bucket>/raw/.
# Cada arquivo vai para a pasta <nome>_<extensão>/ (ex.: raw/events_jsonl/events.jsonl),
# o layout que o job lê e que permite criar uma tabela do Athena por pasta.
#
# Uso (Git Bash, na raiz do repositório): bash aws-lab/scripts/enviar_raw.sh [pasta dos dados]
set -euo pipefail

DADOS="${1:-aws-lab/data/escala}"
BUCKET="$(terraform -chdir=aws-lab/infra output -raw bucket)"

for arquivo in "$DADOS"/*; do
    nome="$(basename "$arquivo")"
    aws s3 cp "$arquivo" "s3://$BUCKET/raw/${nome//./_}/$nome" --only-show-errors
    echo "enviado: raw/${nome//./_}/$nome"
done
date -u +"%Y-%m-%dT%H:%M:%SZ"
aws s3 ls "s3://$BUCKET/raw/" --recursive --human-readable --summarize
