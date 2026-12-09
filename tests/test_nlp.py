import json

from mercadofacil.estagios.nlp import executar, sentimento


def test_regra_do_lexico():
    assert sentimento("adorei muito".split()) == "pos"
    assert sentimento("produto ruim".split()) == "neg"
    assert sentimento("nao gostei".split()) == "neu"  # 1 a 1: empate
    assert sentimento("chegou ontem".split()) == "neu"  # 0 a 0
    assert sentimento("Excelente".split()) == "neu"  # sem mudar maiúsculas: não está no léxico


def test_executar_conta_tokens_e_ordena_por_review_id(tmp_path):
    reviews = [
        {"review_id": "rev-2", "product_id": 1, "rating": 1, "text": "pessimo  defeito\tfeio"},
        {"review_id": "rev-1", "product_id": 1, "rating": 5, "text": "excelente"},
    ]
    entrada = tmp_path / "reviews.jsonl"
    entrada.write_text("\n".join(json.dumps(r) for r in reviews) + "\n", encoding="utf-8")
    saida = tmp_path / "sentiment.csv"
    executar(entrada, saida)
    assert saida.read_text(encoding="utf-8") == (
        "review_id,tokens,sentiment\nrev-1,1,pos\nrev-2,3,neg\n"
    )
