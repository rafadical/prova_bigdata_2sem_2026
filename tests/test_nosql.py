import json

from hypothesis import given
from hypothesis import strategies as st

from mercadofacil.estagios.nosql import (CAMPOS, Colecao, executar,
                                         imprimir_catalogo, parse_catalogo)

texto = st.text(max_size=20)
produto = st.fixed_dictionaries({
    # o parser normaliza: ids e preços podem chegar como número ou como texto
    "product_id": st.integers(0, 10**9) | st.integers(0, 10**9).map(str),
    "category": texto,
    "brand": texto,
    "price": st.floats(allow_nan=False, allow_infinity=False)
             | st.floats(allow_nan=False, allow_infinity=False).map(repr),
    "title": texto,
})


@given(st.lists(produto, max_size=10))
def test_round_trip_parse_print_parse(produtos):
    x = json.dumps(produtos)
    assert parse_catalogo(imprimir_catalogo(parse_catalogo(x))) == parse_catalogo(x)


def test_parser_normaliza_tipos_e_ordem_dos_campos():
    (doc,) = parse_catalogo('[{"title": "t", "price": "9.5", "brand": "b", '
                            '"category": "c", "product_id": "7"}]')
    assert tuple(doc) == CAMPOS
    assert doc["product_id"] == 7 and doc["price"] == 9.5


def test_agregacao_group_e_sort():
    colecao = Colecao()
    colecao.inserir([{"category": c} for c in ["moda", "livros", "moda"]])
    pipeline = [{"$group": {"_id": "$category", "n": {"$sum": 1}}}, {"$sort": {"_id": 1}}]
    assert colecao.agregar(pipeline) == [{"_id": "livros", "n": 1}, {"_id": "moda", "n": 2}]


def test_executar_grava_json_com_chaves_ordenadas(tmp_path):
    entrada = tmp_path / "products.json"
    entrada.write_text(json.dumps([
        {"product_id": 1, "category": "moda", "brand": "a", "price": 1.0, "title": "x"},
        {"product_id": 2, "category": "livros", "brand": "a", "price": 2.0, "title": "y"},
        {"product_id": 3, "category": "moda", "brand": "a", "price": 3.0, "title": "z"},
    ]), encoding="utf-8")
    saida = tmp_path / "catalog_query.json"
    executar(entrada, saida)
    assert list(json.loads(saida.read_text(encoding="utf-8")).items()) == [("livros", 1), ("moda", 2)]
