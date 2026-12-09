# Análise dos resultados

## Resultados na amostra e em escala

Amostra: `data/amostra` (60 eventos). Escala: `gerar_dados.py --modo escala
--seed 42` (5.000.000 eventos), com cada estágio rodando no container.

| Estágio | Amostra | Escala | Tempo em escala |
|---|---|---|---|
| `wordcount` | 10 títulos; mais frequente `premium` (4) | 18 palavras distintas; mais frequente `initech` (50.505) | 1 s |
| `stream` | view 40, add_to_cart 14, purchase 6 | view 3.002.011, add_to_cart 1.497.651, purchase 500.338 (contagem direta do arquivo; ver nota) | não concluiu em 15 min |
| `nosql` | eletrônicos 4, livros 3, moda 3 | 5 categorias, entre 49.497 (esporte) e 50.240 (casa) | < 1 s |
| `rdd` | 6 usuários com compra, total 1.816,26 | 50 usuários com compra | 17 s |
| `sql` | livros 885,52; eletrônicos 679,58; moda 251,16 | casa 25.766.547,13; eletrônicos 25.745.953,17; moda 25.674.345,26; livros 25.315.759,77; esporte 25.076.682,32 | 10 s |
| `dw` | livros, eletrônicos, moda | casa, eletrônicos, moda, livros, esporte | < 1 s |
| `viz` (`pct_share`) | 48,76; 37,42; 13,83 | 20,20; 20,18; 20,12; 19,84; 19,66 | < 1 s |
| `ml` (acurácia) | 0,9444 | 0,8112 | 54 s |
| `nlp` | neg 10, neu 3, pos 2 | neg 416.584, neu 416.760, pos 416.656 | 6 s |

**O que os números mostram**
- **A amostra não representa a escala.** Na amostra, livros lidera com 48,76%
  da receita e só aparecem 3 categorias. Em escala, as 5 categorias ficam
  entre 19,66% e 20,20%, uma diferença de 0,5 ponto percentual entre a
  primeira e a última. Com 60 eventos, qualquer ranking é ruído; uma decisão
  de negócio tirada da amostra estaria errada.
- **O ranking em escala é frágil.** Casa e eletrônicos ficam a
  20.593,96 (0,08%) de distância. Uma variação pequena nos dados troca a
  ordem, e o painel deveria mostrar isso (por exemplo, com intervalos), e
  não só a posição.
- **A distribuição uniforme indica dado sintético**: categorias, palavras dos
  títulos e classes de sentimento aparecem quase na mesma proporção. Isso
  limita o que a análise pode concluir sobre o comportamento real dos
  clientes.
- **O estágio `stream` não escala como foi feito:** ele publica lotes de 20
  linhas e processa um arquivo por micro-lote (`maxFilesPerTrigger=1`),
  para simular a chegada contínua. Em escala, isso dá 250.000 micro-lotes,
  e o processamento não terminou em 15 min. As contagens por tipo em escala
  da tabela vêm da leitura direta do arquivo. Com lotes
  proporcionais ao volume, ou lendo de um Kafka real, o custo por lote
  seria diluído.

## Avaliação crítica do modelo

**Linha de base escolhida: a classe majoritária** (sempre prever "não
converte"). Ela não usa nenhuma feature, então qualquer modelo útil precisa
superá-la. Como só cerca de 10% dos eventos são compra, é uma linha de base
alta e honesta. Comparar com 50% (um chute aleatório) faria qualquer modelo
parecer bom.

| | Amostra (18 no teste) | Escala (1.500.000 no teste) |
|---|---|---|
| Taxa de `converteu = 1` | 10,0% | 10,01% |
| **Linha de base (classe majoritária)** | **0,8889** | **0,9000** |
| **Árvore do estágio `ml`** | **0,9444** | **0,8112** |
| Acurácia no treino | 1,0000 | 0,9995 |
| Profundidade e folhas | 4 e 7 | **143 e 644.969** |
| Precisão e revocação da classe 1 | 1,00 e 0,50 | **0,099 e 0,110** |
| Matriz de confusão `[[VN FP] [FN VP]]` | `[[16 0] [1 1]]` | `[[1.200.281 149.792] [133.479 16.448]]` |
| Importância das features | price_ratio 0,83; user_bucket 0,17; price 0 | price 0,64; price_ratio 0,26; user_bucket 0,09 |

**Conclusão: o modelo não aprendeu nada útil, e em escala é pior que não ter
modelo.**
- **Na amostra**, a vitória (0,9444 contra 0,8889) é **1 acerto a mais** entre
  18 exemplos de teste, com só 2 compras no teste, e a árvore achou 1 delas.
  Isso não tem significância estatística: é o tamanho de uma moeda.
- **Em escala**, a árvore (0,8112) perde 9 pontos para a linha de base (0,90).
  A precisão para compra é 0,099, praticamente a taxa de compra (0,10):
  quando ela diz "vai comprar", acerta tanto quanto um sorteio. As
  features `price`, `price_ratio` e `user_bucket` não carregam sinal sobre a
  conversão nesses dados.
- **Sobreajuste:** 0,9995 no treino contra 0,8112 no teste, com 644.969
  folhas para 3,5 milhões de linhas de treino. Sem limite de profundidade (a
  configuração é fixada pelo enunciado), a árvore decora o ruído.
- **Acurácia é a métrica errada** para uma classe rara: com 10% de compras, ela
  premia quem ignora as compras. Para o negócio, importam a precisão e a
  revocação da classe "compra" (ou a AUC-PR).

## Por que `event_type_idx` não pode ser feature
`event_type_idx` é a codificação numérica de `event_type`, e o rótulo `converteu`
é definido como "o evento é `purchase`". Logo, a feature carrega a resposta.
Na amostra, `event_type_idx = 2` aparece exatamente nos 6 eventos com
`converteu = 1`, e os valores 0 e 1 só aparecem com `converteu = 0`:

| event_type_idx | converteu = 0 | converteu = 1 |
|---|---|---|
| 0 | 40 | 0 |
| 1 | 14 | 0 |
| 2 | 0 | 6 |

Com ela incluída, a mesma árvore e a mesma divisão chegam a acurácia 1.0, contra
0.9444 sem ela. O número sobe porque o modelo lê o rótulo, não porque aprende
algo sobre o comportamento do cliente. É **vazamento de alvo**.

Há também um problema de momento da previsão: o objetivo é estimar, antes de o
cliente agir, se ele vai comprar. Nesse momento o tipo do evento ainda não
existe; quando ele é conhecido, a resposta já é conhecida. Um modelo treinado com
essa coluna não teria o que usar em produção.

Em escala a situação é a mesma: `event_type_idx = 2` aparece nos 500.338
eventos com `converteu = 1`, e em nenhum com `converteu = 0` (3.002.011 com
valor 0 e 1.497.651 com valor 1).

## Sentimento calculado vs. `rating`

| `rating` | neg | neu | pos | Total (escala) |
|---|---|---|---|---|
| 1 | 207.701 | 0 | 0 | 207.701 |
| 2 | 208.883 | 0 | 0 | 208.883 |
| 3 | 0 | 416.760 | 0 | 416.760 |
| 4 | 0 | 0 | 208.363 | 208.363 |
| 5 | 0 | 0 | 208.293 | 208.293 |

A concordância é de **100%**, tanto em escala (1.250.000 reviews) quanto na
amostra (15 reviews: 10 neg com nota 1 ou 2, 3 neu com nota 3, 2 pos com nota
4). O `rating` médio por classe é 1,5 (neg), 3,0 (neu) e 4,5 (pos).

**Isso não prova que o léxico é bom; prova que os textos são poucos e
repetidos.** Em 1,25 milhão de reviews há só **48 palavras distintas**: o
gerador escolhe a frase a partir de um pequeno conjunto de modelos para
cada nota (por exemplo, "razoavel cumpre o basico sem surpresas" para a
nota 3). O léxico contém exatamente as palavras desses modelos, então
acerta tudo. Em textos reais, a concordância seria bem menor.

## Limitações e melhorias

**Sentimento por léxico**
| Limitação | Exemplo | Melhoria |
|---|---|---|
| **Negação** é contada como palavra negativa, e não inverte o sentido | "nao quebrou" soma 2 negativos; "nao gostei" vira empate e cai em neutro | tratar janelas de negação (inverter a polaridade das próximas palavras) |
| **Acentos e grafia**: tokenização por espaço, sem normalização | "ótima", "Ótima" e "otima," não batem com `otima` | minúsculas, remoção de acentos e pontuação antes do léxico |
| **Intensidade**: cada palavra vale 1 | "muito bom" e "bom" pesam igual; "bom" não está no léxico | léxico com pesos (por exemplo, o VADER adaptado ao português) |
| **Vocabulário fechado**: só 23 palavras | gírias, ironia e palavras novas viram neutro | modelo treinado com `rating` como rótulo, como TF-IDF com regressão logística, ou um modelo pré-treinado em português (BERTimbau) |
| **Nada de contexto** | "o produto é ótimo, mas a entrega foi péssima" vira empate | análise por aspecto (produto, entrega, atendimento) |

**Modelo de conversão**
- Limitar a profundidade da árvore (`max_depth`, `min_samples_leaf`) e validar
  com validação cruzada, porque a configuração atual decora o treino.
- Usar a **sequência** de eventos do usuário (já visualizou? já pôs no
  carrinho?) como feature, calculada só com o que aconteceu **antes** do
  evento, para não repetir o vazamento de `event_type_idx`.
- Trocar a acurácia por precisão, revocação e AUC-PR, e escolher o limiar de
  decisão pelo custo de errar (uma oferta inútil contra uma venda perdida).

**Dados e pipeline**
- **Amostra pequena demais para concluir:** 60 eventos dão um ranking de
  categorias diferente do da escala (livros em 1º na amostra, 4º em escala). Toda conclusão deste documento usa a
  escala.
- **Dado sintético:** 50 usuários com cerca de 100.000 eventos cada, 1 evento
  por minuto e categorias equilibradas. Os resultados mostram que o
  pipeline funciona, e não como clientes reais se comportam.
- **Estágio `stream`:** os lotes de 20 linhas e um arquivo por micro-lote
  simulam bem a chegada contínua, mas não escalam (250.000 micro-lotes em
  escala). Eu ajustaria o tamanho do lote ao volume ou leria de um tópico
  Kafka.
- **Ranking frágil:** as 5 categorias ficam entre 19,66% e 20,20% da receita.
  O painel deveria mostrar a margem entre elas, e não só a posição.
