"""Estágio viz: base do dashboard, com a participação de cada categoria na receita.

pct_share = revenue / soma das revenue do arquivo × 100, formatado com f"{x:.2f}",
exatamente na ordem de operações do enunciado.
"""
import csv
from pathlib import Path


def participacao(linhas: list[dict]) -> list[tuple[str, str, int, str]]:
    total = sum(float(linha["revenue"]) for linha in linhas)
    ordenadas = sorted(linhas, key=lambda linha: int(linha["rank"]))
    return [
        (linha["category"], f"{float(linha['revenue']):.2f}", int(linha["rank"]),
         f"{float(linha['revenue']) / total * 100:.2f}")
        for linha in ordenadas
    ]


def executar(entrada: Path, saida: Path) -> None:
    with entrada.open(encoding="utf-8", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))
    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["category", "revenue", "rank", "pct_share"])
        escritor.writerows(participacao(linhas))
