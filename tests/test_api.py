import json
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from mercadofacil.estagios.api import criar_servidor

RESUMO = {"top_category": "livros", "ml_accuracy": 0.9444}


@pytest.fixture()
def base_url(tmp_path):
    (tmp_path / "revenue_by_category.csv").write_text(
        "category,revenue\nmoda,251.16\neletrônicos,679.58\nlivros,885.52\n", encoding="utf-8")
    (tmp_path / "top_categories.csv").write_text(
        "category,revenue,rank\nlivros,885.52,1\neletrônicos,679.58,2\n", encoding="utf-8")
    (tmp_path / "dashboard_dataset.csv").write_text(
        "category,revenue,rank,pct_share\neletrônicos,679.58,2,43.42\nlivros,885.52,1,56.58\n",
        encoding="utf-8")
    (tmp_path / "pipeline_summary.json").write_text(json.dumps(RESUMO), encoding="utf-8")
    servidor = criar_servidor(tmp_path, 0, host="127.0.0.1")  # porta 0: o sistema escolhe uma livre
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_address[1]}"
    servidor.shutdown()
    servidor.server_close()


def _chamar(url, metodo="GET"):
    try:
        with urlopen(Request(url, method=metodo), timeout=5) as resposta:
            return resposta.status, resposta.headers, json.loads(resposta.read().decode("utf-8"))
    except HTTPError as erro:
        return erro.code, erro.headers, json.loads(erro.read().decode("utf-8"))


def test_health(base_url):
    status, headers, corpo = _chamar(base_url + "/health")
    assert (status, corpo) == (200, {"status": "ok"})
    assert headers["Content-Type"] == "application/json; charset=utf-8"


def test_receita_por_categoria_ordenada(base_url):
    _, _, corpo = _chamar(base_url + "/receita-por-categoria")
    assert [item["category"] for item in corpo] == ["eletrônicos", "livros", "moda"]
    assert corpo[0] == {"category": "eletrônicos", "revenue": "679.58"}


def test_uma_categoria_com_acento_e_inexistente(base_url):
    status, _, corpo = _chamar(base_url + "/receita-por-categoria/eletr%C3%B4nicos")
    assert (status, corpo) == (200, {"category": "eletrônicos", "revenue": "679.58"})
    status, _, corpo = _chamar(base_url + "/receita-por-categoria/brinquedos")
    assert status == 404 and "erro" in corpo


def test_top_categorias_por_rank_com_tipos(base_url):
    _, _, corpo = _chamar(base_url + "/top-categorias")
    assert corpo == [
        {"category": "livros", "pct_share": "56.58", "rank": 1, "revenue": "885.52"},
        {"category": "eletrônicos", "pct_share": "43.42", "rank": 2, "revenue": "679.58"},
    ]


def test_resumo(base_url):
    assert _chamar(base_url + "/resumo")[2] == RESUMO


def test_erros_404_e_405(base_url):
    status, _, corpo = _chamar(base_url + "/nao-existe")
    assert status == 404 and "erro" in corpo
    status, headers, corpo = _chamar(base_url + "/health", metodo="POST")
    assert status == 405 and "erro" in corpo and headers["Allow"] == "GET"


def test_requisicoes_concorrentes(base_url):
    with ThreadPoolExecutor(max_workers=20) as pool:
        resultados = list(pool.map(lambda _: _chamar(base_url + "/resumo")[0], range(100)))
    assert resultados == [200] * 100
