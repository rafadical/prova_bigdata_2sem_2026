from mercadofacil.estagios.dw import executar, top_categorias


def _linhas(pares):
    return [{"category": c, "revenue": r} for c, r in pares]


def test_top5_com_desempate_por_categoria():
    linhas = _linhas([("a", "10.00"), ("b", "50.00"), ("c", "30.00"), ("d", "30.00"),
                      ("e", "5.00"), ("f", "40.00"), ("g", "1.00")])
    assert top_categorias(linhas) == [
        ("b", "50.00", 1), ("f", "40.00", 2), ("c", "30.00", 3), ("d", "30.00", 4), ("a", "10.00", 5),
    ]


def test_menos_de_5_categorias_retorna_todas(tmp_path):
    entrada = tmp_path / "revenue_by_category.csv"
    entrada.write_text("category,revenue\nlivros,9.90\nmoda,100.10\n", encoding="utf-8")
    saida = tmp_path / "top_categories.csv"
    executar(entrada, saida)
    assert saida.read_text(encoding="utf-8") == (
        "category,revenue,rank\nmoda,100.10,1\nlivros,9.90,2\n"
    )
