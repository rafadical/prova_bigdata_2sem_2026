import pandas as pd

from mercadofacil.estagios.sql import executar


def test_receita_por_categoria_so_compras_ordenada(tmp_path):
    pd.DataFrame({
        "event_id": ["e1", "e2", "e3", "e4"],
        "user_id": [1, 1, 2, 2],
        "product_id": [10, 10, 20, 20],
        "event_type": ["purchase", "purchase", "purchase", "view"],
        "price": [0.1, 0.2, 5.0, 99.0],  # 0.1 + 0.2 em float daria 0.30000000000000004
        "ts": [1, 2, 3, 4],
    }).to_parquet(tmp_path / "events.parquet")
    pd.DataFrame({
        "product_id": [10, 20],
        "category": ["moda", "livros"],
        "brand": ["a", "b"],
        "price": [1.0, 2.0],
        "title": ["x", "y"],
    }).to_parquet(tmp_path / "products.parquet")
    saida = tmp_path / "revenue_by_category.csv"
    executar(tmp_path, saida)
    assert saida.read_text(encoding="utf-8") == "category,revenue\nlivros,5.00\nmoda,0.30\n"
