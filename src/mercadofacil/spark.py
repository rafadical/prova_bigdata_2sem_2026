"""Sessão Spark local compartilhada pelos estágios."""
from pyspark.sql import SparkSession


def criar_sessao(nome: str) -> SparkSession:
    spark = (
        SparkSession.builder.appName(nome)
        .master("local[*]")
        .config("spark.ui.enabled", "false")  # sem porta web: o container roda sem rede
        .config("spark.sql.shuffle.partitions", "4")  # amostra pequena; 200 (padrão) só gera tarefas vazias
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark
