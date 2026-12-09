"""Job de ETL da MercadoFacil: raw -> silver (+ quarentena) -> gold.

Roda igual no AWS Glue (glueetl, Glue 4.0) e localmente, com caminhos em disco:

  python3 aws-lab/job/job.py --entrada <dir raw> --saida <dir base>

A raw guarda cada arquivo do gerador, sem alteração, numa pasta própria cujo
nome é o do arquivo com "_" no lugar do ponto (events.jsonl -> raw/events_jsonl/).
Assim cada pasta vira uma tabela no Athena sem misturar formatos.

Camadas gravadas em <saida>:
  silver/<tabela>/      Parquet tipado e validado (eventos particionados por ano_mes)
  quarentena/<tabela>/  registros rejeitados, com os valores originais e o motivo
  gold/<tabela>/        tabelas de negócio
Regras documentadas em aws-lab/REGRAS_SILVER.md.
"""
import argparse
import sys

from pyspark.sql import Column, DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

TIPOS_EVENTO = ["view", "add_to_cart", "purchase"]

# coluna -> tipo da silver; o raw é lido todo como texto para detectar tipo inválido
EVENTOS = {"event_id": "string", "user_id": "bigint", "product_id": "bigint",
           "event_type": "string", "price": "decimal(12,2)", "ts": "bigint"}
PRODUTOS = {"product_id": "bigint", "category": "string", "brand": "string",
            "price": "decimal(12,2)", "title": "string"}
REVIEWS = {"review_id": "string", "product_id": "bigint", "rating": "int", "text": "string"}


def pasta_raw(arquivo: str) -> str:
    """events.jsonl -> events_jsonl: pasta da raw que guarda esse arquivo."""
    return arquivo.replace(".", "_")


def _ler_texto(spark: SparkSession, caminho: str, colunas: dict, multilinha: bool = False) -> DataFrame:
    """Lê JSON com todas as colunas como texto; a tipagem é feita na validação.

    Um leitor novo por arquivo: o DataFrameReader guarda opções, e o multiLine
    do catálogo não pode vazar para os arquivos JSONL.
    """
    schema = StructType([StructField(c, StringType()) for c in colunas])
    return spark.read.schema(schema).option("mode", "PERMISSIVE") \
        .option("multiLine", multilinha).json(caminho)


def validar(bruto: DataFrame, tipos: dict, regras: list[tuple[str, Column]],
            chave: str, ordem: list[str], extras: list[str] = ()) -> tuple[DataFrame, DataFrame]:
    """Aplica nulos -> tipos -> regras de negócio -> duplicidade, nessa ordem.

    Cada registro recebe o primeiro motivo de rejeição que encontrar. As regras
    são (motivo, condição de rejeição) sobre as colunas já tipadas.
    `extras` são colunas auxiliares usadas pelas regras (não vão para a saída).
    Devolve (válidos tipados, rejeitados com os valores originais e o motivo).
    """
    tipado = bruto.select(
        *[F.col(c).alias(f"_bruto_{c}") for c in tipos],
        *[F.col(c).cast(t).alias(c) for c, t in tipos.items()], *extras)
    motivos = [F.when(F.col(f"_bruto_{c}").isNull() | (F.trim(F.col(f"_bruto_{c}")) == ""),
                      F.lit(f"nulo:{c}")) for c in tipos]
    motivos += [F.when(F.col(c).isNull(), F.lit(f"tipo_invalido:{c}")) for c in tipos]
    motivos += [F.when(condicao, F.lit(motivo)) for motivo, condicao in regras]
    marcado = tipado.withColumn("motivo", F.coalesce(*motivos))

    # duplicidade só entre registros que passaram nas outras regras: fica o primeiro
    # válido (os já rejeitados vão para o fim da janela e não "ocupam" a 1ª posição)
    janela = Window.partitionBy(chave).orderBy(F.col("motivo").isNotNull(), *ordem)
    marcado = marcado.withColumn(
        "motivo",
        F.when(F.col("motivo").isNull() & (F.row_number().over(janela) > 1), F.lit("duplicado"))
        .otherwise(F.col("motivo")))
    # cache (memória e disco): silver e quarentena saem da mesma leitura da raw
    marcado = marcado.persist()

    validos = marcado.filter(F.col("motivo").isNull()).select(*tipos)
    rejeitados = marcado.filter(F.col("motivo").isNotNull()).select(
        *[F.col(f"_bruto_{c}").alias(c) for c in tipos], "motivo",
        F.current_timestamp().alias("rejeitado_em"))
    return validos, rejeitados


def processar(spark: SparkSession, entrada: str, saida: str) -> dict:
    entrada, saida = entrada.rstrip("/"), saida.rstrip("/")
    produtos_bruto = _ler_texto(spark, f"{entrada}/{pasta_raw('products.json')}", PRODUTOS, multilinha=True)
    produtos, produtos_rej = validar(
        produtos_bruto, PRODUTOS,
        [("preco_invalido", F.col("price") <= 0)],
        chave="product_id", ordem=["title"])
    produtos = produtos.persist()

    eventos_bruto = _ler_texto(spark, f"{entrada}/{pasta_raw('events.jsonl')}", EVENTOS)
    # integridade referencial: marca se o product_id existe no catálogo já validado
    catalogo = produtos.select(F.col("product_id").alias("_id_catalogo"),
                               F.lit(True).alias("_produto_existe"))
    eventos_bruto = eventos_bruto.join(
        F.broadcast(catalogo), F.col("product_id").cast("bigint") == F.col("_id_catalogo"), "left")
    eventos, eventos_rej = validar(
        eventos_bruto, EVENTOS,
        [("event_type_invalido", ~F.col("event_type").isin(TIPOS_EVENTO)),
         ("preco_invalido", F.col("price") <= 0),
         ("ts_invalido", F.col("ts") <= 0),
         ("produto_inexistente", F.col("_produto_existe").isNull())],
        chave="event_id", ordem=["ts", "user_id", "product_id", "event_type", "price"],
        extras=["_produto_existe"])
    eventos = eventos.withColumn(
        "ano_mes", F.date_format(F.from_unixtime("ts"), "yyyy-MM")).persist()

    reviews_bruto = _ler_texto(spark, f"{entrada}/{pasta_raw('reviews.jsonl')}", REVIEWS)
    reviews, reviews_rej = validar(
        reviews_bruto, REVIEWS,
        [("rating_fora_da_faixa", ~F.col("rating").between(1, 5))],
        chave="review_id", ordem=["product_id", "rating", "text"])

    # ---------- silver e quarentena ----------
    eventos.write.mode("overwrite").partitionBy("ano_mes").parquet(f"{saida}/silver/eventos")
    produtos.write.mode("overwrite").parquet(f"{saida}/silver/produtos")
    reviews.write.mode("overwrite").parquet(f"{saida}/silver/reviews")
    for nome, rejeitados in (("eventos", eventos_rej), ("produtos", produtos_rej),
                             ("reviews", reviews_rej)):
        rejeitados.write.mode("overwrite").parquet(f"{saida}/quarentena/{nome}")

    # ---------- gold ----------
    compras_categoria = eventos.join(produtos.select("product_id", "category"), "product_id")
    contagem = lambda tipo: F.sum(F.when(F.col("event_type") == tipo, 1).otherwise(0))  # noqa: E731
    # mesma regra do estágio sql: soma do preço do evento nas compras, por categoria
    receita = compras_categoria.filter(F.col("event_type") == "purchase") \
        .groupBy("category").agg(F.sum("price").cast("decimal(18,2)").alias("revenue")) \
        .orderBy("category")
    funil = compras_categoria.groupBy("category").agg(
        contagem("view").alias("visualizacoes"),
        contagem("add_to_cart").alias("carrinhos"),
        contagem("purchase").alias("compras"),
        F.sum(F.when(F.col("event_type") == "purchase", F.col("price")).otherwise(0))
        .cast("decimal(18,2)").alias("receita"),
    ).withColumn(
        "taxa_conversao_pct",
        F.when(F.col("visualizacoes") > 0,
               F.round(F.col("compras") * 100.0 / F.col("visualizacoes"), 2)),
    ).orderBy("category")
    receita.coalesce(1).write.mode("overwrite").parquet(f"{saida}/gold/receita_por_categoria")
    funil.coalesce(1).write.mode("overwrite").parquet(f"{saida}/gold/funil_por_categoria")

    return {
        "eventos": eventos.count(), "eventos_rejeitados": eventos_rej.count(),
        "produtos": produtos.count(), "produtos_rejeitados": produtos_rej.count(),
        "reviews": reviews.count(), "reviews_rejeitados": reviews_rej.count(),
    }


def main(argv: list[str]) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--entrada", required=True)
    parser.add_argument("--saida", required=True)
    args, _ = parser.parse_known_args(argv)  # o Glue injeta outros argumentos (--JOB_ID etc.)
    spark = SparkSession.builder.appName("mercadofacil-etl") \
        .config("spark.sql.session.timeZone", "UTC").getOrCreate()
    # sem spark.stop(): no Glue quem encerra a sessão é o próprio serviço
    for tabela, n in processar(spark, args.entrada, args.saida).items():
        print(f"[etl] {tabela}: {n}")


if __name__ == "__main__":
    main(sys.argv[1:])
