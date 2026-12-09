# Modelo dimensional da MercadoFacil

## Visão geral
Esquema estrela com duas tabelas fato e quatro dimensões. A dimensão de produto é
compartilhada pelas duas fatos (dimensão conformada), o que permite cruzar
vendas com avaliações do mesmo produto.

```
                      dim_tempo
                          |
    dim_usuario ---- fato_evento ---- dim_tipo_evento
                          |
                     dim_produto
                          |
                     fato_review
```

O DDL completo está em [`modelo-dimensional.sql`](modelo-dimensional.sql).

## Grão
| Fato | Grão | Por quê |
|---|---|---|
| `fato_evento` | um evento de navegação (`view`, `add_to_cart` ou `purchase`) | é o nível mais detalhado dos dados de origem; qualquer agregação (por dia, categoria, usuário, etapa do funil) sai dele sem perder informação |
| `fato_review` | uma review de produto | reviews não têm data nem usuário na origem, então não cabem no grão de evento; misturá-las criaria linhas sem tempo e sem usuário na fato principal |

Escolhi o grão atômico em vez de uma fato já agregada (por exemplo, receita por
categoria por dia) porque o funil de conversão precisa contar visualizações,
carrinhos e compras separadamente, e uma fato agregada só de receita perderia os
eventos que não geram dinheiro (54 de 60 na amostra).

## Dimensões
| Dimensão | Chave | Atributos | Observação |
|---|---|---|---|
| `dim_tempo` | `tempo_key` = AAAAMMDDHH | data, ano, mês, dia, dia da semana, hora, fim de semana | nível de hora; o horário exato fica em `fato_evento.ts_evento` |
| `dim_produto` | `produto_key` (substituta) | `product_id`, título, categoria, marca, preço de catálogo | **SCD tipo 2**: mudança de preço ou categoria gera uma nova versão com `valido_de`, `valido_ate` e `atual` |
| `dim_usuario` | `usuario_key` (substituta) | `user_id`, `user_bucket` | só o identificador pseudônimo; nenhum dado pessoal direto |
| `dim_tipo_evento` | `tipo_evento_key` | `event_type`, etapa do funil (1 a 3), `gera_receita` | dimensão pequena e fixa, que dá ordem ao funil |

**Chaves substitutas:** as dimensões usam chaves próprias (`*_key`), e as chaves da
origem (`product_id`, `user_id`) ficam como atributos. Isso desacopla o warehouse
dos sistemas de origem e é o que permite o SCD tipo 2 em produto: o mesmo
`product_id` pode ter várias versões, cada uma com sua `produto_key`.

**Dimensões degeneradas:** `event_id` e `review_id` ficam na própria fato, porque não
têm outros atributos que justifiquem uma tabela.

## Medidas
| Medida | Fato | Tipo | Observação |
|---|---|---|---|
| `qtd_eventos` | evento | aditiva | sempre 1; somar dá o número de eventos em qualquer corte |
| `receita` | evento | aditiva | igual a `preco_praticado` quando o evento é `purchase` e 0 nos demais; pode ser somada direto, sem filtrar o tipo |
| `preco_praticado` | evento | não aditiva | preço no momento do evento; faz sentido em média, não em soma |
| `razao_preco` | evento | não aditiva | `preco_praticado / preco_catalogo`; mostra desconto ou acréscimo |
| `rating` | review | não aditiva | nota de 1 a 5; usar média |
| `qtd_tokens` | review | aditiva | tamanho da review |

O preço praticado fica na fato, e não só na dimensão, porque na amostra ele
difere do preço de catálogo em todos os 60 eventos. Usar o preço de catálogo
calcularia uma receita errada.

## Consulta analítica
**Pergunta de negócio:** quais categorias convertem melhor visualizações em compras,
e quanto de receita cada uma gera?

A consulta está no final do `modelo-dimensional.sql`. Resultado na amostra:

| categoria | visualizações | carrinhos | compras | conversão (%) | receita |
|---|---|---|---|---|---|
| moda | 8 | 3 | 2 | 25.00 | 251.16 |
| eletronicos | 16 | 4 | 2 | 12.50 | 679.58 |
| livros | 16 | 7 | 2 | 12.50 | 885.52 |

**Leitura:** moda converte o dobro das outras categorias (25% contra 12,5%), mas
gera a menor receita, porque recebe metade das visualizações e tem tíquete menor.
Livros lidera a receita com a mesma conversão de eletrônicos. Para o negócio,
levar mais tráfego para moda tende a render mais compras por visita. A amostra
tem só 60 eventos e 2 compras por categoria, então essa conclusão precisa ser
confirmada no dataset em escala.
