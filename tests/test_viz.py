from mercadofacil.estagios.viz import executar


def test_pct_share_ordenado_por_rank(tmp_path):
    entrada = tmp_path / "top_categories.csv"
    # fora de ordem de propósito; total = 400.00
    entrada.write_text("category,revenue,rank\nb,100.00,2\na,300.00,1\n", encoding="utf-8")
    saida = tmp_path / "dashboard_dataset.csv"
    executar(entrada, saida)
    assert saida.read_text(encoding="utf-8") == (
        "category,revenue,rank,pct_share\na,300.00,1,75.00\nb,100.00,2,25.00\n"
    )


def test_pct_share_arredonda_em_2_casas(tmp_path):
    entrada = tmp_path / "top_categories.csv"
    entrada.write_text("category,revenue,rank\na,1.00,1\nb,1.00,2\nc,1.00,3\n", encoding="utf-8")
    saida = tmp_path / "dashboard_dataset.csv"
    executar(entrada, saida)
    assert [l.split(",")[3] for l in saida.read_text(encoding="utf-8").splitlines()[1:]] == [
        "33.33", "33.33", "33.33"]
