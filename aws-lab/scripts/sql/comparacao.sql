-- Mesma tabela (eventos) em duas organizações físicas, com a mesma pergunta:
-- receita das compras num único mês.
--   A) raw_eventos:    JSON Lines da raw, um arquivo, sem partição
--   B) silver_eventos: Parquet da silver, particionado por ano_mes
CREATE EXTERNAL TABLE IF NOT EXISTS raw_eventos (
    event_id string, user_id bigint, product_id bigint,
    event_type string, price double, ts bigint)
ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerDe'
LOCATION 's3://${BUCKET}/raw/events_jsonl/';

CREATE EXTERNAL TABLE IF NOT EXISTS silver_eventos (
    event_id string, user_id bigint, product_id bigint,
    event_type string, price decimal(12,2), ts bigint)
PARTITIONED BY (ano_mes string)
STORED AS PARQUET
LOCATION 's3://${BUCKET}/silver/eventos/';

MSCK REPAIR TABLE silver_eventos;

-- A) JSON: o Athena lê o arquivo inteiro para filtrar o mês
SELECT count(*) AS compras, sum(price) AS receita
FROM raw_eventos
WHERE event_type = 'purchase'
  AND date_format(from_unixtime(ts), '%Y-%m') = '2024-06';

-- B) Parquet particionado: lê só a pasta ano_mes=2024-06 e só as colunas usadas
SELECT count(*) AS compras, sum(price) AS receita
FROM silver_eventos
WHERE event_type = 'purchase' AND ano_mes = '2024-06';
