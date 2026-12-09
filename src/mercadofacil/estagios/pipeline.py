"""Estágio pipeline: executa os estágios em sequência sobre o diretório bruto
e consolida os resultados em pipeline_summary.json.

Cada estágio grava sua saída num diretório temporário, exatamente como quando é
chamado pelo run.sh; o pipeline só lê essas saídas para montar o resumo.
"""
import csv
import json
import tempfile
from pathlib import Path

from mercadofacil.estagios import dw, ml, nlp, nosql, rdd, sql, stream

SENTIMENTOS = ("neg", "neu", "pos")


def _ler_csv(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def resumir(bruto: Path, trabalho: Path) -> dict:
    saidas = {nome: trabalho / nome for nome in (
        "event_counts.csv", "catalog_query.json", "revenue_by_user.csv",
        "revenue_by_category.csv", "top_categories.csv", "ml_metrics.json", "sentiment.csv")}

    stream.executar(bruto / "events.jsonl", saidas["event_counts.csv"])
    nosql.executar(bruto / "products.json", saidas["catalog_query.json"])
    rdd.executar(bruto / "events.jsonl", saidas["revenue_by_user.csv"])
    sql.executar(bruto, saidas["revenue_by_category.csv"])
    dw.executar(saidas["revenue_by_category.csv"], saidas["top_categories.csv"])
    ml.executar(bruto / "features.parquet", saidas["ml_metrics.json"])
    nlp.executar(bruto / "reviews.jsonl", saidas["sentiment.csv"])

    ranking = _ler_csv(saidas["top_categories.csv"])  # já vem ordenado por rank
    sentimentos = dict.fromkeys(SENTIMENTOS, 0)
    for linha in _ler_csv(saidas["sentiment.csv"]):
        sentimentos[linha["sentiment"]] += 1

    return {
        "event_counts": {l["event_type"]: int(l["count"]) for l in _ler_csv(saidas["event_counts.csv"])},
        "products_por_categoria": json.loads(saidas["catalog_query.json"].read_text(encoding="utf-8")),
        "usuarios_com_receita": len(_ler_csv(saidas["revenue_by_user.csv"])),
        "categorias_ranqueadas": [l["category"] for l in ranking],
        "top_category": ranking[0]["category"] if ranking else None,
        "ml_accuracy": json.loads(saidas["ml_metrics.json"].read_text(encoding="utf-8"))["accuracy"],
        "sentiment_counts": sentimentos,
    }


def executar(entrada: Path, saida: Path) -> None:
    with tempfile.TemporaryDirectory() as trabalho:
        resumo = resumir(entrada, Path(trabalho))
    saida.write_text(json.dumps(resumo, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                     encoding="utf-8")
