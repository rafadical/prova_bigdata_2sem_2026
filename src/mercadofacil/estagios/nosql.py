"""Estágio nosql: catálogo como coleção de documentos e contagem por agregação.

Cada produto é um documento autocontido (modelo de documentos, como no MongoDB).
A contagem por categoria é uma consulta de agregação no formato de pipeline do
MongoDB ($group + $sort), executada sobre a coleção.
"""
import json
from pathlib import Path

CAMPOS = ("product_id", "category", "brand", "price", "title")

# Equivalente a db.produtos.aggregate(CONSULTA_POR_CATEGORIA) no MongoDB
CONSULTA_POR_CATEGORIA = [
    {"$group": {"_id": "$category", "quantidade": {"$sum": 1}}},
    {"$sort": {"_id": 1}},
]


def parse_catalogo(texto: str) -> list[dict]:
    """Parser: JSON -> documentos normalizados, sempre na ordem de CAMPOS."""
    return [
        {
            "product_id": int(doc["product_id"]),
            "category": doc["category"],
            "brand": doc["brand"],
            "price": float(doc["price"]),
            "title": doc["title"],
        }
        for doc in json.loads(texto)
    ]


def imprimir_catalogo(produtos: list[dict]) -> str:
    """Printer: documentos -> JSON (array), preservando a ordem dos campos."""
    return json.dumps(produtos, ensure_ascii=False, indent=2)


class Colecao:
    """Coleção de documentos em memória com um subconjunto do pipeline de agregação."""

    def __init__(self) -> None:
        self._documentos: list[dict] = []

    def inserir(self, documentos: list[dict]) -> None:
        self._documentos.extend(documentos)

    def agregar(self, pipeline: list[dict]) -> list[dict]:
        resultado = list(self._documentos)
        for etapa in pipeline:
            ((operador, especificacao),) = etapa.items()
            resultado = _ETAPAS[operador](resultado, especificacao)
        return resultado


def _group(documentos: list[dict], especificacao: dict) -> list[dict]:
    # shortcut: só aceita {"$sum": <constante>}; ampliar se outra consulta precisar
    campo_chave = especificacao["_id"].lstrip("$")
    acumuladores = {k: v["$sum"] for k, v in especificacao.items() if k != "_id"}
    grupos: dict = {}
    for doc in documentos:
        chave = doc[campo_chave]
        grupo = grupos.setdefault(chave, {"_id": chave, **dict.fromkeys(acumuladores, 0)})
        for campo, valor in acumuladores.items():
            grupo[campo] += valor
    return list(grupos.values())


def _sort(documentos: list[dict], especificacao: dict) -> list[dict]:
    for campo, direcao in reversed(especificacao.items()):
        documentos = sorted(documentos, key=lambda d: d[campo], reverse=direcao < 0)
    return documentos


_ETAPAS = {"$group": _group, "$sort": _sort}


def executar(entrada: Path, saida: Path) -> None:
    produtos = Colecao()
    produtos.inserir(parse_catalogo(entrada.read_text(encoding="utf-8")))
    resultado = {d["_id"]: d["quantidade"] for d in produtos.agregar(CONSULTA_POR_CATEGORIA)}
    saida.write_text(json.dumps(resultado, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                     encoding="utf-8")
