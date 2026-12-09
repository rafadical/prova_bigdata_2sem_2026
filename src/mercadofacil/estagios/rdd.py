"""Estágio rdd: receita por usuário com a API de baixo nível do Spark (RDD).

Transformações (preguiçosas): textFile -> map(json) -> filter(purchase)
-> map((user_id, preço)) -> reduceByKey(soma) -> sortByKey.
Ação (dispara o processamento): collect.
"""
import csv
import json
from decimal import Decimal
from pathlib import Path

from pyspark import RDD, SparkContext

from mercadofacil.spark import criar_sessao


def receita_por_usuario(sc: SparkContext, caminho: str) -> RDD:
    return (
        sc.textFile(caminho)
        .filter(lambda linha: linha.strip())
        .map(json.loads)
        .filter(lambda evento: evento["event_type"] == "purchase")
        # Decimal: soma exata dos centavos, sem erro de arredondamento de float
        .map(lambda evento: (int(evento["user_id"]), Decimal(str(evento["price"]))))
        .reduceByKey(lambda a, b: a + b)
        .sortByKey()
    )


def executar(entrada: Path, saida: Path) -> None:
    spark = criar_sessao("rdd")
    try:
        linhas = receita_por_usuario(spark.sparkContext, str(entrada)).collect()
    finally:
        spark.stop()
    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["user_id", "revenue"])
        escritor.writerows((usuario, f"{receita:.2f}") for usuario, receita in linhas)
