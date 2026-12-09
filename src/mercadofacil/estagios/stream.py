"""Estágio stream: contagem de eventos por tipo, consumindo events.jsonl como fluxo.

O arquivo é fatiado em lotes que chegam a uma pasta monitorada, como um produtor
publicando mensagens. O Spark Structured Streaming lê um lote por micro-batch e
mantém a contagem acumulada (outputMode "complete"). A saída é o estado final,
depois de consumir todos os lotes.
"""
import csv
import tempfile
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.types import (DoubleType, LongType, StringType, StructField,
                               StructType)

from mercadofacil.spark import criar_sessao

SCHEMA = StructType([
    StructField("event_id", StringType()),
    StructField("user_id", LongType()),
    StructField("product_id", LongType()),
    StructField("event_type", StringType()),
    StructField("price", DoubleType()),
    StructField("ts", LongType()),
])
LINHAS_POR_LOTE = 20


def publicar_lotes(entrada: Path, pasta: Path, tamanho: int = LINHAS_POR_LOTE) -> int:
    """Produtor: grava o arquivo em lotes numerados; cada lote vira um micro-batch."""
    linhas = [l for l in entrada.read_text(encoding="utf-8").splitlines() if l.strip()]
    lotes = [linhas[i:i + tamanho] for i in range(0, len(linhas), tamanho)]
    for numero, lote in enumerate(lotes):
        (pasta / f"lote-{numero:05d}.jsonl").write_text("\n".join(lote) + "\n", encoding="utf-8")
    return len(lotes)


def contar_em_fluxo(spark: SparkSession, pasta: Path, checkpoint: Path) -> list[tuple[str, int]]:
    """Consumidor: agregação com estado sobre o fluxo, até esgotar os lotes."""
    eventos = (
        spark.readStream.schema(SCHEMA)
        .option("maxFilesPerTrigger", 1)  # um lote por micro-batch
        .json(str(pasta))
    )
    consulta = (
        eventos.groupBy("event_type").count()
        .writeStream.outputMode("complete")
        .format("memory").queryName("event_counts")
        .option("checkpointLocation", str(checkpoint))
        .trigger(availableNow=True)  # consome tudo o que chegou e encerra
        .start()
    )
    consulta.awaitTermination()
    linhas = spark.sql("SELECT event_type, count FROM event_counts ORDER BY event_type").collect()
    return [(linha["event_type"], linha["count"]) for linha in linhas]


def executar(entrada: Path, saida: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        pasta, checkpoint = Path(tmp, "entrada"), Path(tmp, "checkpoint")
        pasta.mkdir()
        publicar_lotes(entrada, pasta)
        spark = criar_sessao("stream")
        try:
            contagem = contar_em_fluxo(spark, pasta, checkpoint)
        finally:
            spark.stop()
    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["event_type", "count"])
        escritor.writerows(contagem)
