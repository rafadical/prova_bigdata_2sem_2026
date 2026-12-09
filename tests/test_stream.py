import json

from mercadofacil.estagios.stream import executar, publicar_lotes


def _eventos(tmp_path, tipos):
    entrada = tmp_path / "events.jsonl"
    linhas = [json.dumps({"event_id": f"e{i}", "user_id": 1, "product_id": 2,
                          "event_type": t, "price": 1.0, "ts": i})
              for i, t in enumerate(tipos)]
    entrada.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return entrada


def test_publicar_lotes_fatia_o_arquivo(tmp_path):
    entrada = _eventos(tmp_path, ["view"] * 45)
    pasta = tmp_path / "fila"
    pasta.mkdir()
    assert publicar_lotes(entrada, pasta, tamanho=20) == 3


def test_contagem_acumulada_ordenada_por_tipo(tmp_path):
    entrada = _eventos(tmp_path, ["view"] * 25 + ["purchase"] * 3 + ["add_to_cart"] * 2)
    saida = tmp_path / "event_counts.csv"
    executar(entrada, saida)
    assert saida.read_text(encoding="utf-8") == (
        "event_type,count\nadd_to_cart,2\npurchase,3\nview,25\n"
    )
