"""Estágio sql: receita por categoria com a API estruturada do Spark e SQL.

Os dois Parquet viram tabelas temporárias e a junção + agregação é uma consulta
SQL única, otimizada pelo Catalyst.
"""
import csv
from pathlib import Path

from pyspark.sql import SparkSession

from mercadofacil.spark import criar_sessao

# DECIMAL(18,2): os preços têm 2 casas, então a soma é exata (sem erro de float)
CONSULTA = """
SELECT p.category,
       SUM(CAST(e.price AS DECIMAL(18, 2))) AS revenue
FROM events e
JOIN products p ON e.product_id = p.product_id
WHERE e.event_type = 'purchase'
GROUP BY p.category
ORDER BY p.category
"""


def receita_por_categoria(spark: SparkSession, pasta: Path) -> list[tuple[str, str]]:
    spark.read.parquet(str(pasta / "events.parquet")).createOrReplaceTempView("events")
    spark.read.parquet(str(pasta / "products.parquet")).createOrReplaceTempView("products")
    return [(linha["category"], f"{linha['revenue']:.2f}") for linha in spark.sql(CONSULTA).collect()]


def executar(entrada: Path, saida: Path) -> None:
    spark = criar_sessao("sql")
    try:
        linhas = receita_por_categoria(spark, entrada)
    finally:
        spark.stop()
    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["category", "revenue"])
        escritor.writerows(linhas)
