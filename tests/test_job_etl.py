import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import pytest
from pyspark.sql import SparkSession

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("job_etl", RAIZ / "aws-lab" / "job" / "job.py")
job = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(job)

PRODUTOS = [
    {"product_id": 1, "category": "moda", "brand": "a", "price": 10.0, "title": "x"},
    {"product_id": 2, "category": "livros", "brand": "a", "price": 20.0, "title": "y"},
    {"product_id": 3, "category": "moda", "brand": "a", "price": 0, "title": "z"},     # preco_invalido
    {"product_id": 1, "category": "moda", "brand": "a", "price": 10.0, "title": "x2"},  # duplicado
]
EVENTOS = [
    {"event_id": "e1", "user_id": 1, "product_id": 1, "event_type": "purchase", "price": 10.0, "ts": 100},
    {"event_id": "e2", "user_id": 1, "product_id": 1, "event_type": "view", "price": 10.0, "ts": 110},
    {"event_id": "e1", "user_id": 1, "product_id": 1, "event_type": "purchase", "price": 10.0, "ts": 200},
    {"event_id": "e3", "user_id": None, "product_id": 1, "event_type": "view", "price": 10.0, "ts": 120},
    {"event_id": "e4", "user_id": "abc", "product_id": 1, "event_type": "view", "price": 10.0, "ts": 130},
    {"event_id": "e5", "user_id": 1, "product_id": 1, "event_type": "click", "price": 10.0, "ts": 140},
    {"event_id": "e6", "user_id": 1, "product_id": 1, "event_type": "view", "price": -5, "ts": 150},
    {"event_id": "e7", "user_id": 1, "product_id": 999, "event_type": "view", "price": 10.0, "ts": 160},
    {"event_id": "e8", "user_id": 2, "product_id": 2, "event_type": "purchase", "price": 20.5, "ts": 170},
    # mesmo id: a 1ª ocorrência é inválida; a 2ª, válida, precisa ser mantida
    {"event_id": "e9", "user_id": 3, "product_id": 1, "event_type": "view", "price": -1, "ts": 1},
    {"event_id": "e9", "user_id": 3, "product_id": 1, "event_type": "view", "price": 9.0, "ts": 2},
]
REVIEWS = [
    {"review_id": "r1", "product_id": 1, "rating": 5, "text": "bom"},
    {"review_id": "r2", "product_id": 1, "rating": 9, "text": "?"},   # rating_fora_da_faixa
    {"review_id": "r3", "product_id": 1, "rating": 3, "text": None},  # nulo:text
]


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    raw = tmp_path_factory.mktemp("raw")
    for arquivo, conteudo in (
        ("products.json", json.dumps(PRODUTOS)),
        ("events.jsonl", "\n".join(json.dumps(e) for e in EVENTOS)),
        ("reviews.jsonl", "\n".join(json.dumps(r) for r in REVIEWS)),
    ):
        pasta = raw / job.pasta_raw(arquivo)  # mesmo layout da raw no S3
        pasta.mkdir()
        (pasta / arquivo).write_text(conteudo, encoding="utf-8")
    saida = tmp_path_factory.mktemp("lake")
    spark = SparkSession.builder.master("local[2]").config("spark.ui.enabled", "false") \
        .config("spark.sql.session.timeZone", "UTC").getOrCreate()
    contagens = job.processar(spark, str(raw), str(saida))
    yield spark, saida, contagens
    spark.stop()


def _motivos(spark, saida, tabela):
    linhas = spark.read.parquet(str(saida / "quarentena" / tabela)).collect()
    return sorted((l[0], l["motivo"]) for l in linhas)


def test_contagens(resultado):
    _, _, contagens = resultado
    assert contagens == {"eventos": 4, "eventos_rejeitados": 7, "produtos": 2,
                         "produtos_rejeitados": 2, "reviews": 1, "reviews_rejeitados": 2}


def test_quarentena_de_eventos_com_motivo(resultado):
    spark, saida, _ = resultado
    assert _motivos(spark, saida, "eventos") == [
        ("e1", "duplicado"), ("e3", "nulo:user_id"), ("e4", "tipo_invalido:user_id"),
        ("e5", "event_type_invalido"), ("e6", "preco_invalido"), ("e7", "produto_inexistente"),
        ("e9", "preco_invalido"),
    ]


def test_quarentena_de_produtos_e_reviews(resultado):
    spark, saida, _ = resultado
    assert _motivos(spark, saida, "produtos") == [("1", "duplicado"), ("3", "preco_invalido")]
    assert _motivos(spark, saida, "reviews") == [("r2", "rating_fora_da_faixa"), ("r3", "nulo:text")]


def test_silver_tipada_e_particionada(resultado):
    spark, saida, _ = resultado
    eventos = spark.read.parquet(str(saida / "silver" / "eventos"))
    assert dict(eventos.dtypes)["price"] == "decimal(12,2)"
    assert {r.ano_mes for r in eventos.select("ano_mes").distinct().collect()} == {"1970-01"}
    mantido = eventos.filter("event_id = 'e9'").collect()
    assert len(mantido) == 1 and mantido[0].price == Decimal("9.00")


def test_gold(resultado):
    spark, saida, _ = resultado
    receita = spark.read.parquet(str(saida / "gold" / "receita_por_categoria")).orderBy("category").collect()
    assert [(r.category, r.revenue) for r in receita] == [("livros", Decimal("20.50")), ("moda", Decimal("10.00"))]
    funil = {r.category: r for r in spark.read.parquet(str(saida / "gold" / "funil_por_categoria")).collect()}
    assert (funil["moda"].visualizacoes, funil["moda"].compras, funil["moda"].taxa_conversao_pct) == (2, 1, 50.0)
