"""Estágio nlp: sentimento das reviews por léxico.

Tokenização por espaço em branco (str.split). Cada token que está no léxico
positivo soma 1 em pos; no negativo, 1 em neg. Mais pos -> "pos", mais neg ->
"neg", empate (inclusive 0 a 0) -> "neu".
"""
import csv
import json
from pathlib import Path

POSITIVOS = frozenset(
    "excelente adorei recomendo otima rapida satisfeito perfeito funcionou "
    "bem gostei muito bastante super qualidade".split())
NEGATIVOS = frozenset(
    "pessimo quebrou nao ruim defeito horrivel decepcionado fraco perda".split())


def sentimento(tokens: list[str]) -> str:
    pos = sum(token in POSITIVOS for token in tokens)
    neg = sum(token in NEGATIVOS for token in tokens)
    if pos > neg:
        return "pos"
    if neg > pos:
        return "neg"
    return "neu"


def analisar(linhas: list[str]) -> list[tuple[str, int, str]]:
    reviews = [json.loads(linha) for linha in linhas if linha.strip()]
    resultado = []
    for review in sorted(reviews, key=lambda r: r["review_id"]):
        tokens = review["text"].split()
        resultado.append((review["review_id"], len(tokens), sentimento(tokens)))
    return resultado


def executar(entrada: Path, saida: Path) -> None:
    linhas = entrada.read_text(encoding="utf-8").splitlines()
    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["review_id", "tokens", "sentiment"])
        escritor.writerows(analisar(linhas))
