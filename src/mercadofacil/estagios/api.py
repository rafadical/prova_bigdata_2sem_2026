"""Estágio api: serviço HTTP de consulta sobre as saídas do pipeline.

Lê os arquivos uma vez na inicialização e só consulta (não escreve nada).
ThreadingHTTPServer atende cada requisição numa thread própria, então clientes
concorrentes não esperam uns pelos outros.
"""
import csv
import json
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

PREFIXO_CATEGORIA = "/receita-por-categoria/"


def _ler_csv(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def carregar_dados(pasta: Path) -> tuple[dict, dict]:
    """Devolve (resposta de cada rota fixa, receita indexada por categoria)."""
    receita = sorted(
        ({"category": l["category"], "revenue": l["revenue"]}
         for l in _ler_csv(pasta / "revenue_by_category.csv")),
        key=lambda item: item["category"])
    _ler_csv(pasta / "top_categories.csv")  # exigido na entrada; falha cedo se faltar
    top = sorted(
        ({"category": l["category"], "revenue": l["revenue"], "rank": int(l["rank"]),
          "pct_share": l["pct_share"]} for l in _ler_csv(pasta / "dashboard_dataset.csv")),
        key=lambda item: item["rank"])
    resumo = json.loads((pasta / "pipeline_summary.json").read_text(encoding="utf-8"))
    rotas = {
        "/health": {"status": "ok"},
        "/receita-por-categoria": receita,
        "/top-categorias": top,
        "/resumo": resumo,
    }
    return rotas, {item["category"]: item for item in receita}


def criar_servidor(pasta: Path, porta: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    rotas, categorias = carregar_dados(pasta)

    class Manipulador(BaseHTTPRequestHandler):
        def _responder(self, status: HTTPStatus, corpo) -> None:
            conteudo = json.dumps(corpo, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(conteudo)))
            if status == HTTPStatus.METHOD_NOT_ALLOWED:
                self.send_header("Allow", "GET")
            self.end_headers()
            self.wfile.write(conteudo)

        def _caminho(self) -> str:
            caminho = urlsplit(self.path).path
            return caminho.rstrip("/") or "/"

        def _rota_existe(self, caminho: str) -> bool:
            return caminho in rotas or caminho.startswith(PREFIXO_CATEGORIA)

        def do_GET(self) -> None:
            caminho = self._caminho()
            if caminho.startswith(PREFIXO_CATEGORIA):
                categoria = unquote(caminho[len(PREFIXO_CATEGORIA):])
                item = categorias.get(categoria)
                if item is None:
                    self._responder(HTTPStatus.NOT_FOUND, {"erro": f"categoria '{categoria}' não encontrada"})
                else:
                    self._responder(HTTPStatus.OK, item)
            elif self._rota_existe(caminho):
                self._responder(HTTPStatus.OK, rotas[caminho])
            else:
                self._responder(HTTPStatus.NOT_FOUND, {"erro": f"caminho '{caminho}' não existe"})

        def _metodo_nao_permitido(self) -> None:
            if self._rota_existe(self._caminho()):
                self._responder(HTTPStatus.METHOD_NOT_ALLOWED,
                                {"erro": f"método {self.command} não permitido; use GET"})
            else:
                self._responder(HTTPStatus.NOT_FOUND, {"erro": f"caminho '{self._caminho()}' não existe"})

        do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _metodo_nao_permitido

    servidor = ThreadingHTTPServer((host, porta), Manipulador)
    servidor.daemon_threads = True
    return servidor


def executar(entrada: Path, porta: int) -> int:
    servidor = criar_servidor(entrada, porta)
    print(f"API pronta em http://0.0.0.0:{porta}", file=sys.stderr, flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0
