"""Gera o desenho de arquitetura em dois formatos a partir da mesma descrição:

  docs/img/arquitetura.excalidraw  fonte editável (abrir em https://excalidraw.com)
  docs/img/arquitetura.png         imagem usada no planejamento.md

Uso (precisa de matplotlib): python3 scripts/desenhar_arquitetura.py [pasta de saída]
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

LARGURA, ALTURA = 1600, 900

# camada -> (fundo, borda)
CORES = {
    "origem": ("#e9ecef", "#495057"),
    "raw": ("#dee2e6", "#495057"),
    "proc": ("#d0ebff", "#1971c2"),
    "silver": ("#a5d8ff", "#1864ab"),
    "quarentena": ("#ffc9c9", "#c92a2a"),
    "gold": ("#ffec99", "#e67700"),
    "consumo": ("#b2f2bb", "#2b8a3e"),
    "nota": ("#ffffff", "#868e96"),
}

ZONAS = [  # (x, y, largura, altura, título, cor da borda)
    (250, 30, 1330, 400, "LOCAL: container Docker (Python 3.10, JDK 17, PySpark 3.5.1), sem rede", "#1971c2"),
    (250, 450, 1330, 430, "NUVEM: AWS Learner Lab, us-east-1", "#e67700"),
]

CAIXAS = {  # id: (x, y, largura, altura, camada, texto)
    "origem": (20, 370, 200, 160, "origem",
               "Origem\ngerar_dados.py (seed 42)\n\namostra: 60 eventos\nescala: 5 mi eventos\n(938,7 MiB)"),
    "entrada": (280, 100, 210, 120, "raw",
                "Entrada local\ndata/amostra ou escala\nJSONL · JSON ·\nParquet · TXT"),
    "estagios": (530, 80, 250, 160, "proc",
                 "./run.sh <estágio>\nwordcount (MapReduce)\nstream (Structured\nStreaming)\nnosql · rdd · sql"),
    "analise": (820, 80, 220, 160, "proc",
                "Análise e DW\nml (árvore de decisão)\nnlp (léxico)\ndw (ranking) · viz"),
    "pipeline": (1080, 100, 200, 120, "gold",
                 "pipeline\npipeline_summary.json\n+ CSVs de saída"),
    "consumo_local": (1320, 100, 230, 120, "consumo",
                      "Consumo local\nAPI HTTP :8000\n(5 endpoints GET)\ngráficos PNG"),
    "job_local": (530, 290, 250, 110, "proc",
                  "job.py em modo local\nexecutar_local.sh\n(gold = estágio sql)"),
    "s3_raw": (280, 560, 210, 120, "raw",
               "S3 raw/\narquivos sem alteração\n1 pasta por arquivo"),
    "glue": (530, 560, 210, 120, "proc",
             "Glue Job\nmercadofacil-etl\nGlue 4.0 · G.1X × 2\njob.py · LabRole"),
    "silver": (790, 520, 210, 100, "silver",
               "S3 silver/\nParquet tipado\neventos por ano_mes"),
    "quarentena": (790, 660, 210, 85, "quarentena",
                   "S3 quarentena/\nrejeitados + motivo"),
    "gold": (1050, 560, 210, 120, "gold",
             "S3 gold/\nreceita_por_categoria\nfunil_por_categoria"),
    "catalogo": (1050, 740, 210, 100, "nota",
                 "Crawler\nGlue Data Catalog\nmercadofacil_gold"),
    "athena": (1320, 560, 230, 120, "consumo",
               "Athena\nworkgroup\nmercadofacil-consultas"),
    "terraform": (280, 770, 460, 80, "nota",
                  "Terraform (aws 5.31.0): bucket via CloudFormation,\nGlue Job, Crawler, Catálogo e Athena"),
}

# rotas com cotovelo (pontos absolutos) para setas que cruzariam outras caixas
ROTAS = {("silver", "athena"): [(895, 520), (895, 498), (1435, 498), (1435, 560)]}
# posição do rótulo quando o meio da seta cai em cima de outro texto
POS_ROTULO = {("job_local", "glue"): (705, 528), ("silver", "athena"): (1165, 498)}

SETAS = [  # (de, para, rótulo, tracejada)
    ("origem", "entrada", "", False),
    ("origem", "s3_raw", "enviar_raw.sh", False),
    ("entrada", "estagios", "", False),
    ("estagios", "analise", "", False),
    ("analise", "pipeline", "", False),
    ("pipeline", "consumo_local", "", False),
    ("entrada", "job_local", "", False),
    ("job_local", "glue", "mesmo código", True),
    ("s3_raw", "glue", "", False),
    ("glue", "silver", "", False),
    ("glue", "quarentena", "", False),
    ("silver", "gold", "", False),
    ("gold", "catalogo", "", False),
    ("catalogo", "athena", "", False),
    ("gold", "athena", "", False),
    ("silver", "athena", "comparação", True),
]


def _centro(c):
    x, y, w, h = CAIXAS[c][:4]
    return x + w / 2, y + h / 2


def _borda(de, para):
    """Pontos de saída e chegada da seta, na borda das caixas."""
    (x1, y1), (x2, y2) = _centro(de), _centro(para)

    def corta(c, dx, dy):
        x, y, w, h = CAIXAS[c][:4]
        fx = (w / 2) / abs(dx) if dx else float("inf")
        fy = (h / 2) / abs(dy) if dy else float("inf")
        f = min(fx, fy)
        return f * dx, f * dy

    dx, dy = x2 - x1, y2 - y1
    ax, ay = corta(de, dx, dy)
    bx, by = corta(para, -dx, -dy)
    return (x1 + ax, y1 + ay), (x2 + bx, y2 + by)


def _pontos(de, para):
    return ROTAS.get((de, para)) or list(_borda(de, para))


def _rotulo(de, para):
    if (de, para) in POS_ROTULO:
        return POS_ROTULO[(de, para)]
    (x1, y1), (x2, y2) = _borda(de, para)
    return (x1 + x2) / 2, (y1 + y2) / 2 - 10


def gerar_excalidraw() -> dict:
    elementos, semente = [], [1]

    def base(id_, tipo, x, y, w, h, **extra):
        semente[0] += 1
        return {"id": id_, "type": tipo, "x": x, "y": y, "width": w, "height": h, "angle": 0,
                "strokeColor": "#1e1e1e", "backgroundColor": "transparent", "fillStyle": "solid",
                "strokeWidth": 2, "strokeStyle": "solid", "roughness": 1, "opacity": 100,
                "groupIds": [], "frameId": None, "roundness": None, "seed": semente[0],
                "version": 1, "versionNonce": semente[0], "isDeleted": False,
                "boundElements": [], "updated": 1, "link": None, "locked": False, **extra}

    def texto(id_, x, y, w, h, conteudo, tamanho=16, container=None, alinhar="center"):
        return base(id_, "text", x, y, w, h, text=conteudo, originalText=conteudo, fontSize=tamanho,
                    fontFamily=2, textAlign=alinhar, verticalAlign="middle", containerId=container,
                    lineHeight=1.25, autoResize=True)

    for i, (x, y, w, h, titulo, cor) in enumerate(ZONAS):
        elementos.append(base(f"zona{i}", "rectangle", x, y, w, h, strokeColor=cor, strokeStyle="dashed",
                              roundness={"type": 3}))
        elementos.append(texto(f"zona{i}_t", x + 15, y + 8, w - 30, 22, titulo, 18, alinhar="left"))
    for id_, (x, y, w, h, camada, conteudo) in CAIXAS.items():
        fundo, borda = CORES[camada]
        caixa = base(id_, "rectangle", x, y, w, h, strokeColor=borda, backgroundColor=fundo,
                     roundness={"type": 3}, boundElements=[{"type": "text", "id": f"{id_}_t"}])
        elementos.append(caixa)
        elementos.append(texto(f"{id_}_t", x + 5, y + 5, w - 10, h - 10, conteudo, container=id_))
    for i, (de, para, rotulo, tracejada) in enumerate(SETAS):
        pts = _pontos(de, para)
        (x1, y1), (x2, y2) = pts[0], pts[-1]
        seta = base(f"seta{i}", "arrow", x1, y1, x2 - x1, y2 - y1,
                    strokeStyle="dashed" if tracejada else "solid",
                    points=[[px - x1, py - y1] for px, py in pts], lastCommittedPoint=None,
                    startBinding={"elementId": de, "focus": 0, "gap": 4},
                    endBinding={"elementId": para, "focus": 0, "gap": 4},
                    startArrowhead=None, endArrowhead="arrow", roundness={"type": 2})
        for c in (de, para):
            next(e for e in elementos if e["id"] == c)["boundElements"].append({"type": "arrow", "id": seta["id"]})
        elementos.append(seta)
        if rotulo:
            lx, ly = _rotulo(de, para)
            elementos.append(texto(f"seta{i}_t", lx - 60, ly - 10, 120, 20, rotulo, 14))
    return {"type": "excalidraw", "version": 2, "source": "https://excalidraw.com",
            "elements": elementos, "appState": {"viewBackgroundColor": "#ffffff", "gridSize": None},
            "files": {}}


def gerar_png(caminho: Path) -> None:
    fig = plt.figure(figsize=(LARGURA / 100, ALTURA / 100), dpi=150)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, LARGURA)
    ax.set_ylim(ALTURA, 0)
    ax.axis("off")
    for x, y, w, h, titulo, cor in ZONAS:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=14",
                                    fill=False, edgecolor=cor, linestyle="--", linewidth=1.6))
        ax.text(x + 15, y + 18, titulo, fontsize=11.5, fontweight="bold", color=cor, va="center")
    for x, y, w, h, camada, conteudo in CAIXAS.values():
        fundo, borda = CORES[camada]
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=10",
                                    facecolor=fundo, edgecolor=borda, linewidth=1.6))
        titulo, _, resto = conteudo.partition("\n")
        linha = 9.5 / 72 * 100 * 1.35  # altura de uma linha em unidades do desenho (100 por polegada)
        topo = y + h / 2 - conteudo.count("\n") * linha / 2
        ax.text(x + w / 2, topo, titulo, ha="center", va="center", fontsize=9.5,
                fontweight="bold", color="#1e1e1e")
        ax.text(x + w / 2, topo + linha / 2, resto, ha="center", va="top", fontsize=9.5,
                color="#1e1e1e", linespacing=1.35)
    for de, para, rotulo, tracejada in SETAS:
        pts = _pontos(de, para)
        estilo = "--" if tracejada else "-"
        for (ax1, ay1), (ax2, ay2) in zip(pts[:-2], pts[1:-1]):  # trechos do cotovelo, sem ponta
            ax.plot([ax1, ax2], [ay1, ay2], color="#343a40", linewidth=1.4, linestyle=estilo)
        ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=14,
                                     linewidth=1.4, color="#343a40", linestyle=estilo,
                                     shrinkA=0 if len(pts) > 2 else 3, shrinkB=3))
        if rotulo:
            lx, ly = _rotulo(de, para)
            ax.text(lx, ly, rotulo, ha="center", va="center", fontsize=8.5,
                    color="#343a40", bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
    legenda = [("raw", "raw"), ("silver", "silver"), ("quarentena", "quarentena"),
               ("gold", "gold"), ("consumo", "consumo")]
    for i, (camada, nome) in enumerate(legenda):
        fundo, borda = CORES[camada]
        x = 1290 + (i % 3) * 82
        y = 800 + (i // 3) * 32
        ax.add_patch(FancyBboxPatch((x, y), 18, 18, boxstyle="round,pad=0,rounding_size=3",
                                    facecolor=fundo, edgecolor=borda))
        ax.text(x + 24, y + 9, nome, fontsize=8.5, va="center")
    fig.savefig(caminho, dpi=150, facecolor="white")
    plt.close(fig)


def main() -> None:
    saida = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/img")
    saida.mkdir(parents=True, exist_ok=True)
    desenho = gerar_excalidraw()
    ids = {e["id"] for e in desenho["elements"]}
    assert all(c in CAIXAS for s in SETAS for c in s[:2]) and len(ids) == len(desenho["elements"])
    (saida / "arquitetura.excalidraw").write_text(json.dumps(desenho, ensure_ascii=False, indent=1),
                                                  encoding="utf-8")
    gerar_png(saida / "arquitetura.png")
    print(f"gerados: {saida}/arquitetura.excalidraw e {saida}/arquitetura.png")


if __name__ == "__main__":
    main()
