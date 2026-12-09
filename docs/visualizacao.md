# Visualização

Os dois gráficos foram gerados pelo script `scripts/gerar_graficos.py` a partir
dos resultados dos estágios, sobre a amostra. O script fica fora do `run.sh`
porque usa `matplotlib`, que não faz parte do ambiente da correção.

## Gráfico 1: Quais categorias concentram a receita?
![Receita por categoria](img/receita_por_categoria.png)

**Fonte:** `dashboard_dataset.csv` (estágios `sql` → `dw` → `viz`).

**Leitura:** livros responde por quase metade da receita (48,76%), e livros
mais eletrônicos somam 86% do total; moda fica com 13,83%.

**Por que barras horizontais:** a pergunta é de comparação de magnitude entre
poucas categorias, e o comprimento da barra é a forma mais precisa de comparar
valores. A orientação horizontal deixa o nome da categoria legível e ordena de
cima para baixo pelo `rank`. Não usei pizza porque ângulos são difíceis de
comparar quando as fatias são próximas. A participação percentual vai escrita ao
lado de cada barra, junto com o valor em reais, então o gráfico responde às duas
coisas sem precisar de um segundo eixo.

## Gráfico 2: Onde o funil perde clientes em cada categoria?
![Funil por categoria](img/funil_por_categoria.png)

**Fonte:** `events.jsonl` + `products.json` (mesma junção do modelo dimensional).

**Leitura:** a maior perda acontece entre visualização e carrinho em eletrônicos
(16 → 4). Moda tem metade das visualizações das outras categorias, mas converte o
dobro (25% contra 12,5%), e livros é a categoria que mais leva ao carrinho
(7 de 16).

**Por que barras agrupadas:** a pergunta compara as três etapas dentro de cada
categoria e as categorias entre si, e as barras agrupadas mostram as duas coisas
com uma base comum em zero. As etapas têm ordem, por isso usam tons do mais
claro ao mais escuro da mesma cor, em vez de três cores sem relação. A taxa de
conversão fica no rótulo de cada categoria, para não colocar um segundo eixo
com outra escala no mesmo gráfico.

## Ressalva
A amostra tem 60 eventos e 2 compras por categoria; os padrões acima são
ilustrativos e precisam ser confirmados no dataset em escala.
