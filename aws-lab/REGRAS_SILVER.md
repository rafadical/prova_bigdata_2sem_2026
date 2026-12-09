# Regras da camada silver

O job (`aws-lab/job/job.py`) lê os arquivos da `raw` **com todas as colunas como
texto** e aplica as verificações abaixo. Cada registro recebe o **primeiro**
motivo de rejeição que encontrar, nesta ordem:

1. **Nulo**: campo obrigatório ausente, nulo ou vazio → `nulo:<coluna>`
2. **Tipo**: valor que não converte para o tipo da silver → `tipo_invalido:<coluna>`
3. **Regras de negócio** da tabela (abaixo)
4. **Duplicidade** pela chave: entre os registros que passaram em 1 a 3, fica o
   primeiro; os demais → `duplicado`

Registros aprovados vão para `silver/<tabela>/` (Parquet tipado). Rejeitados vão
para `quarentena/<tabela>/` com os **valores originais** (como texto), a coluna
`motivo` e `rejeitado_em` (data e hora da execução), para que possam ser
corrigidos e reprocessados.

Ler tudo como texto é o que permite separar "veio nulo" de "veio com tipo
errado": se o Spark tipasse na leitura, `"abc"` em `user_id` viraria nulo e o
motivo real se perderia.

## Camadas
| Camada | Conteúdo | Formato |
|---|---|---|
| `raw/` | arquivos do gerador, sem nenhuma alteração | JSONL, JSON, Parquet, TXT |
| `silver/` | dados tipados e validados, uma pasta por tabela | Parquet; `eventos` particionado por `ano_mes` |
| `quarentena/` | rejeitados, com o motivo | Parquet |
| `gold/` | tabelas de negócio, lidas pelo crawler e consultadas no Athena | Parquet |

## eventos (`raw/events.jsonl` → `silver/eventos/`)
| Coluna | Tipo na silver | Obrigatória |
|---|---|---|
| `event_id` | string | sim |
| `user_id` | bigint | sim |
| `product_id` | bigint | sim |
| `event_type` | string | sim |
| `price` | decimal(12,2) | sim |
| `ts` | bigint (epoch em segundos) | sim |

| Motivo | Regra | Por quê |
|---|---|---|
| `event_type_invalido` | `event_type` fora de `view`, `add_to_cart`, `purchase` | o funil e a receita só têm significado para esses três tipos |
| `preco_invalido` | `price <= 0` | preço zero ou negativo distorce a receita; desconto já vem no preço do evento |
| `ts_invalido` | `ts <= 0` | data anterior a 1970 indica campo corrompido e geraria partição errada |
| `produto_inexistente` | `product_id` não está na silver de produtos | sem produto não há categoria; a compra sumiria em silêncio na junção da gold |
| `duplicado` | mesmo `event_id` | o mesmo evento contado duas vezes infla receita e funil |

**Desempate da duplicidade:** fica o registro de menor `ts` (depois `user_id`,
`product_id`, `event_type`, `price`, para o resultado ser determinístico).
Registros já rejeitados por outro motivo não contam: se a primeira ocorrência
de um `event_id` tem preço inválido e a segunda é válida, a segunda é mantida.

**Coluna derivada:** `ano_mes` (`yyyy-MM`, em UTC, a partir de `ts`), usada como
partição. Com 1 evento por minuto, os 5 milhões de eventos cobrem cerca de 9,5
anos: cerca de 115 partições mensais. Partição diária geraria cerca de 3.500
pastas pequenas, o que piora a leitura no Athena.

## produtos (`raw/products.json` → `silver/produtos/`)
| Coluna | Tipo na silver | Obrigatória |
|---|---|---|
| `product_id` | bigint | sim |
| `category` | string | sim |
| `brand` | string | sim |
| `price` | decimal(12,2) | sim |
| `title` | string | sim |

| Motivo | Regra |
|---|---|
| `preco_invalido` | `price <= 0` |
| `duplicado` | mesmo `product_id` (fica o de menor `title`) |

A silver de produtos é validada **antes** dos eventos, porque a regra
`produto_inexistente` consulta essa silver.

## reviews (`raw/reviews.jsonl` → `silver/reviews/`)
| Coluna | Tipo na silver | Obrigatória |
|---|---|---|
| `review_id` | string | sim |
| `product_id` | bigint | sim |
| `rating` | int | sim |
| `text` | string | sim |

| Motivo | Regra |
|---|---|
| `rating_fora_da_faixa` | `rating` fora de 1 a 5 |
| `duplicado` | mesmo `review_id` |

## Testes
`tests/test_job_etl.py` monta uma `raw` com um caso de cada regra (nulo, tipo
inválido, domínio, preço, produto inexistente, duplicado e duplicado cuja primeira
ocorrência é inválida) e confere o motivo de cada rejeitado, os tipos da silver,
a partição e os valores da gold.

## Resultado no dataset gerado
O gerador produz dados limpos: numa execução local com 100.000 eventos, nenhuma
linha foi para a quarentena (100.000 eventos, 5.000 produtos e 25.000 reviews
aprovados). As regras existem para os dados reais, que chegam sujos; o teste
acima prova que cada uma funciona.
