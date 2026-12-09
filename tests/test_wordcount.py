from mercadofacil.estagios.wordcount import contar, executar


def test_ordena_por_contagem_e_desempata_por_palavra():
    # maiúsculas são palavras diferentes; empate em 2 resolvido por ordem alfabética
    assert contar(["b a b", "A a"]) == [("a", 2), ("b", 2), ("A", 1)]


def test_executar_grava_csv_no_formato(tmp_path):
    entrada = tmp_path / "titles.txt"
    entrada.write_text("x y x\n", encoding="utf-8")
    saida = tmp_path / "wordcount.csv"
    executar(entrada, saida)
    assert saida.read_text(encoding="utf-8") == "word,count\nx,2\ny,1\n"
