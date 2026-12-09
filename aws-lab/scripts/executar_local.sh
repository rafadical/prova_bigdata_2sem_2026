#!/usr/bin/env bash
# Roda o job de ETL localmente, no container do Dockerfile, sobre um volume pequeno,
# e confere a gold receita_por_categoria contra o estágio sql sobre os mesmos dados.
#
# Uso, na raiz do repositório:
#   docker build -t prova-bigdata .
#   docker run --rm prova-bigdata bash aws-lab/scripts/executar_local.sh [volume]
set -euo pipefail

VOLUME="${1:-100000}"
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DADOS=/tmp/escala-local
LAGO=/tmp/lago-local

echo "== gerando $VOLUME eventos em $DADOS"
python3 "$RAIZ/gerar_dados.py" --modo escala --seed 42 --volume "$VOLUME" --saida "$DADOS" >/dev/null

# mesmo layout da raw no S3: cada arquivo na pasta <nome>_<extensão>/
RAW=/tmp/raw-local
rm -rf "$RAW" "$LAGO"
for arquivo in "$DADOS"/*; do
    nome="$(basename "$arquivo")"
    mkdir -p "$RAW/${nome//./_}" && cp "$arquivo" "$RAW/${nome//./_}/"
done

echo "== job: raw -> silver/quarentena -> gold"
inicio=$(date +%s)
python3 "$RAIZ/aws-lab/job/job.py" --entrada "$RAW" --saida "$LAGO" 2>/dev/null | grep '^\[etl\]'
echo "   tempo: $(( $(date +%s) - inicio )) s"

echo "== conferência com o estágio sql"
"$RAIZ/run.sh" sql --input "$DADOS" --output /tmp/sql-local.csv >/dev/null 2>&1
python3 - "$LAGO" <<'PY'
import sys
import pandas as pd

lago = sys.argv[1]
gold = pd.read_parquet(f"{lago}/gold/receita_por_categoria").sort_values("category")
gold["revenue"] = gold["revenue"].map(lambda d: f"{d:.2f}")
sql = pd.read_csv("/tmp/sql-local.csv", dtype=str)
print(gold.to_string(index=False))
print(pd.read_parquet(f"{lago}/gold/funil_por_categoria").sort_values("category").to_string(index=False))
if gold.values.tolist() != sql.values.tolist():
    sys.exit("DIVERGENTE: gold receita_por_categoria != estágio sql")
print("OK: gold receita_por_categoria igual ao estágio sql")
PY
