"""Gera os gráficos de docs/img a partir dos resultados dos estágios.

Não faz parte do run.sh: usa matplotlib, que fica fora do requirements.txt
para o ambiente da correção continuar igual ao pedido. Uso, na raiz do repositório:

  docker run --rm -v "$PWD:/app" prova-bigdata bash -c \
    "pip install -q matplotlib==3.8.4 && PYTHONPATH=src python3 scripts/gerar_graficos.py data/amostra docs/img"
"""
import csv
import json
import sys
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from mercadofacil.estagios import dw, sql, viz  # noqa: E402

# Paleta: azul padrão (série única) e rampa sequencial azul para as etapas do funil
AZUL = "#257de0"
ETAPAS = {"view": ("Visualização", "#9dc8f7"),
          "add_to_cart": ("Carrinho", "#338ced"),
          "purchase": ("Compra", "#1757ac")}
TINTA, TINTA_2, GRADE, EIXO = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def _brl(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _estilo(ax) -> None:
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)
    ax.spines["bottom"].set_color(EIXO)
    ax.tick_params(colors=TINTA_2, length=0)
    ax.set_axisbelow(True)


def dashboard(pasta_dados: Path) -> list[dict]:
    """Roda sql -> dw -> viz, como o pipeline, e devolve o dashboard_dataset."""
    with tempfile.TemporaryDirectory() as tmp:
        receita, top, base = (Path(tmp, n) for n in
                              ("revenue_by_category.csv", "top_categories.csv", "dashboard_dataset.csv"))
        sql.executar(pasta_dados, receita)
        dw.executar(receita, top)
        viz.executar(top, base)
        with base.open(encoding="utf-8") as arquivo:
            return list(csv.DictReader(arquivo))


def grafico_receita(linhas: list[dict], destino: Path) -> None:
    categorias = [l["category"] for l in linhas][::-1]  # rank 1 no topo
    receitas = [float(l["revenue"]) for l in linhas][::-1]
    fatias = [float(l["pct_share"]) for l in linhas][::-1]
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150)
    ax.barh(categorias, receitas, height=0.45, color=AZUL, edgecolor="white", linewidth=2)
    for y, (valor, fatia) in enumerate(zip(receitas, fatias)):
        ax.text(valor + max(receitas) * 0.01, y, f"{_brl(valor)}  ({fatia:.2f}%".replace(".", ",") + ")",
                va="center", color=TINTA, fontsize=10)
    _estilo(ax)
    ax.grid(axis="x", color=GRADE, linewidth=0.8)
    ax.set_xlim(0, max(receitas) * 1.35)
    ax.set_xlabel("Receita (R$)", color=TINTA_2)
    ax.tick_params(axis="y", labelsize=11, labelcolor=TINTA)
    ax.set_title("Quais categorias concentram a receita?", loc="left", color=TINTA, fontsize=13)
    fig.tight_layout()
    fig.savefig(destino)
    plt.close(fig)


def funil(pasta_dados: Path) -> dict[str, dict[str, int]]:
    catalogo = {p["product_id"]: p["category"] for p in
                json.loads((pasta_dados / "products.json").read_text(encoding="utf-8"))}
    contagem: dict[str, dict[str, int]] = {}
    for linha in (pasta_dados / "events.jsonl").read_text(encoding="utf-8").splitlines():
        if linha.strip():
            evento = json.loads(linha)
            categoria = contagem.setdefault(catalogo[evento["product_id"]], dict.fromkeys(ETAPAS, 0))
            categoria[evento["event_type"]] += 1
    return dict(sorted(contagem.items()))


def grafico_funil(contagem: dict[str, dict[str, int]], destino: Path) -> None:
    categorias = list(contagem)
    largura = 0.26
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=150)
    for i, (etapa, (nome, cor)) in enumerate(ETAPAS.items()):
        xs = [x + (i - 1) * largura for x in range(len(categorias))]
        valores = [contagem[c][etapa] for c in categorias]
        ax.bar(xs, valores, width=largura, color=cor, edgecolor="white", linewidth=2, label=nome)
        for x, v in zip(xs, valores):
            ax.text(x, v + 0.3, str(v), ha="center", color=TINTA, fontsize=9)
    rotulos = [f"{c}\nconversão {100 * contagem[c]['purchase'] / contagem[c]['view']:.1f}%".replace(".", ",")
               for c in categorias]
    ax.set_xticks(range(len(categorias)), rotulos)
    _estilo(ax)
    ax.grid(axis="y", color=GRADE, linewidth=0.8)
    ax.set_ylabel("Eventos", color=TINTA_2)
    ax.tick_params(axis="x", labelsize=10, labelcolor=TINTA)
    ax.legend(frameon=False, loc="upper right", labelcolor=TINTA_2)
    ax.set_title("Onde o funil perde clientes em cada categoria?", loc="left", color=TINTA, fontsize=13)
    fig.tight_layout()
    fig.savefig(destino)
    plt.close(fig)


def main(pasta_dados: str, pasta_saida: str) -> None:
    dados, saida = Path(pasta_dados), Path(pasta_saida)
    saida.mkdir(parents=True, exist_ok=True)
    grafico_receita(dashboard(dados), saida / "receita_por_categoria.png")
    grafico_funil(funil(dados), saida / "funil_por_categoria.png")


if __name__ == "__main__":
    main(*sys.argv[1:3])
