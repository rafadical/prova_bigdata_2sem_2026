import json
from pathlib import Path

from mercadofacil.estagios.pipeline import executar

AMOSTRA = Path(__file__).resolve().parents[1] / "data" / "amostra"


def test_resumo_da_amostra(tmp_path):
    saida = tmp_path / "pipeline_summary.json"
    executar(AMOSTRA, saida)
    resumo = json.loads(saida.read_text(encoding="utf-8"))
    assert list(resumo) == sorted(resumo)  # chaves ordenadas
    assert resumo == {
        "categorias_ranqueadas": ["livros", "eletronicos", "moda"],
        "event_counts": {"add_to_cart": 14, "purchase": 6, "view": 40},
        "ml_accuracy": 0.9444,
        "products_por_categoria": {"eletronicos": 4, "livros": 3, "moda": 3},
        "sentiment_counts": {"neg": 10, "neu": 3, "pos": 2},
        "top_category": "livros",
        "usuarios_com_receita": 6,
    }
