# API de consulta (estágio `api`)

Serviço HTTP somente leitura sobre as saídas do pipeline. Lê os arquivos uma vez
na inicialização e não escreve nada. Roda no container, sem rede e sem AWS.

## Como subir

```bash
# 1. gerar as entradas (cada estágio grava um arquivo)
./run.sh sql      --input data/amostra --output saida/revenue_by_category.csv
./run.sh dw       --input saida/revenue_by_category.csv --output saida/top_categories.csv
./run.sh viz      --input saida/top_categories.csv --output saida/dashboard_dataset.csv
./run.sh pipeline --input data/amostra --output saida/pipeline_summary.json

# 2. subir a API (porta padrão 8000); fica em primeiro plano até Ctrl+C
./run.sh api --input saida --port 8000
```

No Docker, publicando a porta:

```bash
docker build -t prova-bigdata .
docker run --rm -p 8000:8000 -v "$PWD/saida:/saida" prova-bigdata ./run.sh api --input /saida
```

Entrada obrigatória (diretório): `revenue_by_category.csv`, `top_categories.csv`,
`dashboard_dataset.csv` e `pipeline_summary.json`. Se algum faltar, o processo
termina com código 1 antes de abrir a porta. A API responde em `/health` em
cerca de 1 segundo (medido no container).

## Contrato

Todas as respostas são JSON em UTF-8 (`Content-Type: application/json; charset=utf-8`),
com chaves ordenadas. Valores monetários e percentuais vêm como texto com 2 casas.

| Método e caminho | Sucesso | Resposta |
|---|---|---|
| `GET /health` | 200 | `{"status": "ok"}` |
| `GET /receita-por-categoria` | 200 | lista de `{"category", "revenue"}`, ordenada por `category` |
| `GET /receita-por-categoria/{categoria}` | 200 | um objeto `{"category", "revenue"}` |
| `GET /top-categorias` | 200 | lista de `{"category", "pct_share", "rank", "revenue"}`, ordenada por `rank` (`rank` inteiro) |
| `GET /resumo` | 200 | conteúdo de `pipeline_summary.json` |

A categoria no caminho pode ter acento, codificada em URL
(`/receita-por-categoria/eletr%C3%B4nicos`). Barra no final e query string são
ignoradas.

## Erros

| Situação | Status | Corpo |
|---|---|---|
| categoria inexistente em `/receita-por-categoria/{categoria}` | 404 | `{"erro": "categoria 'xyz' não encontrada"}` |
| caminho inexistente | 404 | `{"erro": "caminho '/nada' não existe"}` |
| método diferente de GET num caminho existente | 405 | `{"erro": "método POST não permitido; use GET"}`, com cabeçalho `Allow: GET` |

## Exemplos (resultados da amostra)

```bash
curl -s http://localhost:8000/health
# {"status": "ok"}

curl -s http://localhost:8000/receita-por-categoria
# [{"category": "eletronicos", "revenue": "679.58"}, {"category": "livros", "revenue": "885.52"}, {"category": "moda", "revenue": "251.16"}]

curl -s http://localhost:8000/receita-por-categoria/livros
# {"category": "livros", "revenue": "885.52"}

curl -s -i http://localhost:8000/receita-por-categoria/xyz
# HTTP/1.0 404 Not Found
# {"erro": "categoria 'xyz' não encontrada"}

curl -s http://localhost:8000/top-categorias
# [{"category": "livros", "pct_share": "48.76", "rank": 1, "revenue": "885.52"},
#  {"category": "eletronicos", "pct_share": "37.42", "rank": 2, "revenue": "679.58"},
#  {"category": "moda", "pct_share": "13.83", "rank": 3, "revenue": "251.16"}]

curl -s http://localhost:8000/resumo
# {"categorias_ranqueadas": ["livros", "eletronicos", "moda"], "event_counts": {...}, "ml_accuracy": 0.9444, ...}

curl -s -i -X POST http://localhost:8000/resumo
# HTTP/1.0 405 Method Not Allowed
# Allow: GET
# {"erro": "método POST não permitido; use GET"}
```

## Testes

`tests/test_api.py` sobe o servidor numa porta livre e cobre: os cinco
endpoints, categoria com acento, 404, 405 com `Allow` e 100 requisições
simultâneas (20 clientes em paralelo).
