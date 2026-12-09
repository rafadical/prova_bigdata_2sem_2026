import json

import pandas as pd

from mercadofacil.estagios.ml import FEATURES, executar


def test_grava_acuracia_arredondada_e_ignora_event_type_idx(tmp_path):
    n = 40
    dados = pd.DataFrame({
        "event_id": [f"e{i}" for i in range(n)],
        "price": [float(i) for i in range(n)],
        "price_ratio": [1.0] * n,
        "user_bucket": [i % 3 for i in range(n)],
        # rótulo determinado pelo preço: a árvore acerta tudo
        "converteu": [int(i >= 20) for i in range(n)],
        # coluna que "vaza" o rótulo invertido; se fosse usada, quebraria a previsão
        "event_type_idx": [int(i < 20) for i in range(n)],
    })
    entrada = tmp_path / "features.parquet"
    dados.to_parquet(entrada)
    saida = tmp_path / "ml_metrics.json"
    executar(entrada, saida)
    assert json.loads(saida.read_text(encoding="utf-8")) == {"accuracy": 1.0}
    assert "event_type_idx" not in FEATURES
