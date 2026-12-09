"""Ponto de entrada: python -m mercadofacil <estagio> --input X --output Y."""
import argparse
import importlib
import sys
from pathlib import Path

ESTAGIOS = ("wordcount", "stream", "nosql", "rdd", "sql", "ml",
            "nlp", "dw", "viz", "pipeline", "api")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="run.sh")
    parser.add_argument("estagio", choices=ESTAGIOS)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    if not args.input.exists():
        print(f"erro: entrada inexistente: {args.input}", file=sys.stderr)
        return 1

    modulo = importlib.import_module(f"mercadofacil.estagios.{args.estagio}")
    if args.estagio == "api":
        return modulo.executar(args.input, args.port) or 0
    if args.output is None:
        parser.error("--output é obrigatório para este estágio")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    modulo.executar(args.input, args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
