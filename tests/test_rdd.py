import json

from mercadofacil.estagios.rdd import executar


def test_receita_so_de_compras_ordenada_por_usuario_numerico(tmp_path):
    eventos = [
        (10, "purchase", 0.1), (10, "purchase", 0.2),  # 0.1 + 0.2 em float daria 0.30000000000000004
        (9, "purchase", 5.0),
        (2, "view", 99.0),  # sem compra: não aparece
        (9, "add_to_cart", 1.0),
    ]
    entrada = tmp_path / "events.jsonl"
    entrada.write_text("\n".join(
        json.dumps({"event_id": f"e{i}", "user_id": u, "product_id": 1,
                    "event_type": t, "price": p, "ts": i})
        for i, (u, t, p) in enumerate(eventos)) + "\n", encoding="utf-8")
    saida = tmp_path / "revenue_by_user.csv"
    executar(entrada, saida)
    # 9 antes de 10: ordenação numérica, não alfabética
    assert saida.read_text(encoding="utf-8") == "user_id,revenue\n9,5.00\n10,0.30\n"
