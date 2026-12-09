"""Estágio dw: ranking das categorias por receita, como consulta analítica.

A saída do estágio sql é carregada numa tabela (SQLite em memória) e o ranking
é uma função de janela (ROW_NUMBER), a mesma construção usada sobre a tabela
fato num data warehouse.
"""
import csv
import sqlite3
from decimal import Decimal
from pathlib import Path

LIMITE = 5

# revenue fica em centavos inteiros: ordenação e empate exatos, sem float
CONSULTA_TOP = """
SELECT category, revenue_centavos, posicao
FROM (
    SELECT category,
           revenue_centavos,
           ROW_NUMBER() OVER (ORDER BY revenue_centavos DESC, category ASC) AS posicao
    FROM receita_categoria
)
WHERE posicao <= ?
ORDER BY posicao
"""


def top_categorias(linhas: list[dict], limite: int = LIMITE) -> list[tuple[str, str, int]]:
    with sqlite3.connect(":memory:") as banco:
        banco.execute("CREATE TABLE receita_categoria (category TEXT, revenue_centavos INTEGER)")
        banco.executemany(
            "INSERT INTO receita_categoria VALUES (?, ?)",
            ((linha["category"], int(Decimal(linha["revenue"]) * 100)) for linha in linhas))
        resultado = banco.execute(CONSULTA_TOP, (limite,)).fetchall()
    return [(categoria, f"{Decimal(centavos) / 100:.2f}", posicao)
            for categoria, centavos, posicao in resultado]


def executar(entrada: Path, saida: Path) -> None:
    with entrada.open(encoding="utf-8", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))
    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["category", "revenue", "rank"])
        escritor.writerows(top_categorias(linhas))
