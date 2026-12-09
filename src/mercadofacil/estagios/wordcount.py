"""Estágio wordcount: contagem de palavras no paradigma MapReduce.

Etapas explícitas, como num job Hadoop:
  1. split   - divide a entrada em blocos de linhas (cada bloco = um mapper)
  2. map     - cada palavra de cada linha vira o par (palavra, 1)
  3. shuffle - agrupa os pares pela chave (palavra), em ordem de chave
  4. reduce  - soma os valores de cada chave
"""
import csv
from collections import defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path

LINHAS_POR_SPLIT = 1000


def dividir(linhas: list[str], tamanho: int = LINHAS_POR_SPLIT) -> list[list[str]]:
    """Split: como o HDFS divide o arquivo em blocos, cada um vai para um mapper."""
    return [linhas[i:i + tamanho] for i in range(0, len(linhas), tamanho)]


def mapear(split: Iterable[str]) -> Iterator[tuple[str, int]]:
    """Map: emite (palavra, 1) para cada token separado por espaço."""
    for linha in split:
        for palavra in linha.split():
            yield palavra, 1


def embaralhar(pares: Iterable[tuple[str, int]]) -> dict[str, list[int]]:
    """Shuffle: junta todos os valores da mesma chave, vindos de qualquer mapper."""
    grupos: dict[str, list[int]] = defaultdict(list)
    for palavra, valor in pares:
        grupos[palavra].append(valor)
    return dict(sorted(grupos.items()))


def reduzir(palavra: str, valores: list[int]) -> tuple[str, int]:
    """Reduce: soma as ocorrências de uma palavra."""
    return palavra, sum(valores)


def contar(linhas: list[str]) -> list[tuple[str, int]]:
    pares = [par for split in dividir(linhas) for par in mapear(split)]
    grupos = embaralhar(pares)
    resultado = [reduzir(palavra, valores) for palavra, valores in grupos.items()]
    return sorted(resultado, key=lambda wc: (-wc[1], wc[0]))


def executar(entrada: Path, saida: Path) -> None:
    linhas = entrada.read_text(encoding="utf-8").splitlines()
    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["word", "count"])
        escritor.writerows(contar(linhas))
