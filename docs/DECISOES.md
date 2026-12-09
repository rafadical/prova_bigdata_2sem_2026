# Decisões técnicas

> Template. Apague as instruções em itálico e preencha tudo com as **suas**
> escolhas. Cada estágio e cada parte da nuvem precisa de uma entrada.
> Argumentos genéricos ("é a mais usada", "é mais fácil") não pontuam.
> Use fatos dos dados da MercadoFacil: tamanho, formato, cardinalidade,
> distribuição, custo, tempo medido.

## Como preencher uma entrada

| Campo | O que escrever |
|---|---|
| **Problema** | O que o estágio precisa resolver, em uma frase, com o contexto dos dados. |
| **Escolha** | O que você usou (ferramenta, API, técnica ou modelo) e como ficou o desenho. |
| **Alternativas consideradas** | Ao menos uma outra opção real, e o que ela faria diferente. |
| **Por que a escolha** | Argumentos ligados ao problema e aos dados, com números ou testes seus quando possível. |
| **Limitações e riscos** | Onde a sua escolha falha, fica cara ou não escala. |
| **O que mudaria em outro cenário** | Que mudança nos dados ou nos requisitos faria você trocar de escolha. |

### Exemplo de forma (domínio fictício, não faz parte da prova)

> **Problema:** deduplicar 2 milhões de cadastros de clientes de uma rede de
> farmácias que chegam em CSV diário.
> **Escolha:** chave composta de CPF normalizado e data de nascimento, mantendo o registro mais recente.
> **Alternativas consideradas:** comparação aproximada de nomes.
> **Por que a escolha:** 98% dos registros têm CPF válido (medido em 50 mil
> linhas), a chave exata é determinística e roda em uma passada. A comparação aproximada custaria
> comparações quadráticas sem ganho para esses 98%.
> **Limitações e riscos:** os 2% sem CPF não são deduplicados; CPF digitado errado gera duplicata.
> **O que mudaria:** se a proporção sem CPF passasse de 10%, eu avaliaria combinar com comparação aproximada.

---

## wordcount
- **Problema:** contar as palavras dos títulos de produto (`titles.txt`, 10 linhas na
  amostra e uma por produto em escala), preservando maiúsculas, com ordenação por
  contagem decrescente e desempate alfabético.
- **Escolha:** MapReduce em Python puro com as quatro etapas em funções separadas:
  `dividir` (split), `mapear` (map), `embaralhar` (shuffle) e `reduzir` (reduce).
- **Alternativas consideradas:** (1) Hadoop Streaming com mapper e reducer em
  scripts; (2) Spark com `flatMap` e `reduceByKey`; (3) `collections.Counter`.
- **Por que a escolha:** o container da correção não tem Hadoop nem rede, e subir
  HDFS e YARN para 10 linhas custaria mais que o processamento. O Spark já é o tema
  dos estágios `rdd` e `sql`, e o `Counter` esconderia as etapas que o tema pede.
  Funções separadas deixam cada fase visível e testável, e a mesma lógica de
  `mapear` e `reduzir` serviria de mapper e reducer no Hadoop Streaming.
- **Limitações e riscos:** roda num único processo e guarda tudo em memória, então
  não distribui de verdade. O shuffle em dicionário não aguentaria milhões de
  títulos numa máquina pequena.
- **O que mudaria em outro cenário:** com títulos na casa de GB, eu levaria
  `mapear` e `reduzir` para o Hadoop Streaming ou para o `reduceByKey` do Spark e
  adicionaria um combiner (soma parcial no mapper) para reduzir o shuffle.

## stream
- **Problema:** contar os eventos por `event_type` (60 eventos na amostra, 5 milhões
  em escala) consumindo-os como fluxo, e entregar a contagem acumulada ao final.
- **Escolha:** Spark Structured Streaming com fonte de arquivos. Um produtor fatia o
  `events.jsonl` em lotes de 20 linhas numa pasta monitorada; o consumidor lê um lote
  por micro-batch (`maxFilesPerTrigger=1`), agrega com estado (`groupBy().count()`,
  modo `complete`) e encerra com o gatilho `availableNow` quando a fila esvazia.
- **Alternativas consideradas:** (1) Kafka como broker, com o Spark lendo do tópico;
  (2) ler o arquivo linha a linha em Python, mantendo um contador.
- **Por que a escolha:** a correção roda sem rede e sem serviços extras, e o Kafka
  exigiria um broker (e um ZooKeeper ou KRaft) dentro do container só para 60
  eventos. A fonte de arquivos mantém o mesmo modelo do Kafka (micro-batches,
  checkpoint de offsets, estado agregado) e o código de agregação seria o mesmo
  trocando `.json(pasta)` por `.format("kafka")`. O laço em Python não mostra
  nenhum conceito de streaming (estado, gatilho, modo de saída).
- **Limitações e riscos:** a "chegada" dos lotes é simulada; o checkpoint fica numa
  pasta temporária, então uma nova execução recomeça do zero; o modo `complete`
  mantém toda a tabela de resultado em memória, o que só é viável porque
  `event_type` tem 3 valores.
- **O que mudaria em outro cenário:** com eventos chegando de verdade, eu usaria
  Kafka como fonte, checkpoint em armazenamento durável (S3) e janelas de tempo
  sobre `ts` com watermark, em vez de uma contagem global.

## NoSQL
- **Problema:** guardar o catálogo (10 produtos na amostra, 5 campos cada) num modelo
  NoSQL e contar os produtos por categoria como uma consulta nesse modelo, com
  parser e printer que preservem os dados na ida e volta.
- **Escolha:** modelo de documentos (estilo MongoDB). Cada produto é um documento
  autocontido numa coleção; a contagem é um pipeline de agregação
  `[$group por category com $sum: 1, $sort por _id]`, executado por uma coleção em
  memória que implementa as etapas `$group` e `$sort`.
- **Alternativas consideradas:** (1) chave-valor (Redis), com um contador por
  categoria; (2) colunar (Cassandra), com uma tabela particionada por categoria;
  (3) um MongoDB real no container.
- **Por que a escolha:** o produto já chega como objeto JSON com campos fixos e é
  sempre lido inteiro, que é o caso de uso do modelo de documentos. O chave-valor
  exigiria manter o contador à parte a cada inserção e não responderia a outras
  consultas sem novas chaves. O colunar obriga a desenhar a tabela pela consulta,
  o que é excessivo para 10 produtos. Um MongoDB real precisaria de um serviço
  rodando no container da correção, que é executado sem rede; por isso a consulta
  segue a sintaxe do MongoDB e roda igual num `db.produtos.aggregate(...)`.
- **Limitações e riscos:** a coleção é em memória e só implementa `$group` com
  `$sum` constante e `$sort`. Não há índices nem persistência, e o catálogo
  inteiro precisa caber na memória.
- **O que mudaria em outro cenário:** com milhões de produtos ou consultas
  concorrentes, eu usaria um MongoDB real com índice em `category`, mantendo o
  mesmo pipeline.

## RDD
- **Problema:** somar o `price` dos eventos `purchase` por `user_id` (6 de 60
  eventos são compras na amostra; em escala, uma fração de 5 milhões) e listar só
  quem comprou, em ordem numérica de usuário, com 2 casas decimais.
- **Escolha:** API RDD do Spark: `textFile` → `map(json.loads)` →
  `filter(purchase)` → `map((user_id, Decimal(preço)))` → `reduceByKey(soma)` →
  `sortByKey()`, com uma única ação (`collect`) no final.
- **Alternativas consideradas:** (1) `groupByKey` seguido de soma; (2) somar o
  preço como `float`; (3) DataFrame com `groupBy().sum()`.
- **Por que a escolha:** o `reduceByKey` soma parcialmente dentro de cada partição
  antes do shuffle, então trafega um valor por usuário por partição, enquanto o
  `groupByKey` enviaria todos os preços pela rede, o que pesa com 5 milhões de
  eventos. O `Decimal` soma os preços (2 casas, conferido na amostra) sem erro de
  ponto flutuante, que poderia mudar a segunda casa decimal. O DataFrame é a API
  estruturada, que o enunciado veta neste estágio.
- **Limitações e riscos:** o RDD não passa pelo otimizador Catalyst, e cada linha
  é lida como texto e desserializada em Python, o que é mais lento que o leitor
  JSON nativo do Spark. O `Decimal` é mais lento que `float`. O `collect` traz o
  resultado para o driver, viável porque há um registro por comprador.
- **O que mudaria em outro cenário:** sem a exigência da API de baixo nível, eu
  usaria DataFrame com `DecimalType`. Com milhões de compradores, gravaria a saída
  com `saveAsTextFile` e juntaria as partes, em vez de usar `collect`.

## SQL
- **Problema:** somar o `price` dos eventos `purchase` por categoria de produto, o
  que exige juntar eventos (60 na amostra, 5 milhões em escala) com o catálogo
  (10 produtos) por `product_id`.
- **Escolha:** API estruturada do Spark: os dois Parquet são lidos como DataFrame,
  registrados como tabelas temporárias e consultados com um único `SELECT ... JOIN
  ... WHERE ... GROUP BY ... ORDER BY`, somando em `DECIMAL(18,2)`.
- **Alternativas consideradas:** (1) a mesma lógica com métodos de DataFrame
  (`join`, `filter`, `groupBy().agg()`); (2) ler os `.jsonl`/`.json` em vez dos
  Parquet; (3) somar o preço como `double`.
- **Por que a escolha:** o enunciado pede a agregação em SQL, e a consulta fica
  legível para quem conhece o modelo dimensional (é a mesma pergunta que a camada
  gold responde no Athena). Os dois caminhos geram o mesmo plano no Catalyst, que
  aplica o filtro de `purchase` antes da junção e, como o catálogo é pequeno,
  escolhe um broadcast join (sem shuffle dos eventos). O Parquet já traz o schema
  tipado e permite ler só as colunas usadas. O `DECIMAL` evita que erros de float
  mudem a segunda casa decimal.
- **Limitações e riscos:** a junção é interna, então uma compra de produto
  inexistente no catálogo é descartada sem aviso (conferido: na amostra não há
  nenhuma). O `collect` traz o resultado ao driver, viável porque há uma linha por
  categoria.
- **O que mudaria em outro cenário:** com produtos faltando no catálogo, eu usaria
  `LEFT JOIN` e uma categoria "desconhecida" para não perder receita, e mandaria
  essas compras para a quarentena, como na camada silver da AWS.

## ML
- **Problema:** prever se um evento vira compra (`converteu`) a partir de preço,
  razão de preço e faixa do usuário, com resultado reproduzível (60 eventos na
  amostra, 6 compras, ou seja, 10% de positivos).
- **Escolha:** `DecisionTreeClassifier(random_state=42)` com as features `price`,
  `price_ratio`, `user_bucket`, divisão 70/30 com `random_state=42` e acurácia
  arredondada em 4 casas, exatamente como fixado no enunciado. O Parquet é lido
  com pandas.
- **Alternativas consideradas:** (1) Spark MLlib (`DecisionTreeClassifier` do
  `pyspark.ml`); (2) incluir `event_type_idx` como feature; (3) medir com F1 ou
  AUC em vez de acurácia.
- **Por que a escolha:** a configuração foi fixada para que o resultado bata com
  o do professor, e só o scikit-learn com a mesma divisão reproduz o mesmo número.
  O MLlib usaria outro algoritmo de divisão e outra aleatoriedade, e para 60
  linhas subir o Spark não traz ganho. O `event_type_idx` foi excluído porque o
  valor 2 coincide exatamente com `converteu = 1` (conferido na amostra): é
  vazamento de alvo e leva a acurácia a 1.0 sem aprender nada.
- **Limitações e riscos:** com 10% de positivos, a acurácia engana: sempre prever
  "não comprou" já acerta 0.8889 no conjunto de teste, contra 0.9444 da árvore
  (1 acerto a mais em 18). Uma árvore sem limite de profundidade decora o treino
  com facilidade.
- **O que mudaria em outro cenário:** sem a configuração fixa, eu usaria validação
  cruzada estratificada, F1 ou AUC da classe positiva e limitaria a profundidade
  da árvore. Em escala, treinaria com o MLlib para não precisar trazer milhões de
  linhas para a memória do pandas.

## NLP
- **Problema:** classificar o sentimento de 15 reviews curtas (5 a 6 tokens cada,
  todas em minúsculas e sem pontuação na amostra) como `pos`, `neg` ou `neu` e
  contar seus tokens.
- **Escolha:** Python puro: tokenização por `str.split()`, léxicos do enunciado em
  `frozenset` (consulta em tempo constante) e contagem de acertos em cada léxico,
  seguindo a regra de desempate do enunciado.
- **Alternativas consideradas:** (1) normalizar o texto (minúsculas, remover
  acentos e pontuação) antes de comparar; (2) tratar negação ("nao recomendo"
  invertendo o termo seguinte); (3) um modelo treinado (por exemplo, TF-IDF com
  regressão logística) usando o `rating` como rótulo.
- **Por que a escolha:** a saída é comparada valor a valor com a regra exata do
  enunciado, então qualquer normalização ou tratamento de negação mudaria o
  resultado esperado. Na amostra os textos já chegam em minúsculas e sem
  pontuação, então normalizar não mudaria nada aqui. Um modelo treinado precisaria
  de muito mais que 15 exemplos e não seria a regra pedida.
- **Limitações e riscos:** não entende negação ("nao recomendo" conta um negativo
  e um positivo), não reconhece variações ("rapido" não casa com "rapida") e
  palavras com maiúscula ou pontuação colada ("Excelente!") ficam fora do léxico.
- **O que mudaria em outro cenário:** com textos reais, eu normalizaria
  maiúsculas, acentos e pontuação, trataria negação e mediria a concordância com o
  `rating`. Com volume grande, trocaria o léxico fixo por um modelo treinado
  com as próprias reviews.

## DW
- **Problema:** ranquear as categorias pela receita calculada no estágio `sql` (3
  categorias na amostra) e devolver as 5 maiores, com desempate alfabético e
  posições únicas.
- **Escolha:** carregar o `revenue_by_category.csv` numa tabela SQLite em memória,
  com a receita em centavos inteiros, e ranquear com a função de janela
  `ROW_NUMBER() OVER (ORDER BY revenue_centavos DESC, category ASC)`, filtrando
  `posicao <= 5`.
- **Alternativas consideradas:** (1) ordenar em Python com `sorted` e fatiar os
  5 primeiros; (2) `RANK()` em vez de `ROW_NUMBER()`; (3) Spark SQL com a mesma
  função de janela.
- **Por que a escolha:** o ranking com função de janela é a construção típica de
  consulta analítica sobre um data warehouse, e a mesma consulta roda no Athena
  sobre a camada gold. O `RANK()` daria a mesma posição a categorias empatadas,
  mas o enunciado exige desempate por nome, então cada categoria precisa de uma
  posição única. O SQLite vem com o Python e não precisa de serviço; subir o Spark
  para ranquear 3 linhas custaria segundos sem ganho. Centavos inteiros tornam a
  comparação de empate exata.
- **Limitações e riscos:** o SQLite em memória serve para o volume de uma linha por
  categoria, não para consultar a tabela fato inteira. A conversão para centavos
  supõe receita com no máximo 2 casas, o que vale porque a entrada vem do estágio
  `sql`.
- **O que mudaria em outro cenário:** com o modelo dimensional materializado, eu
  rodaria o ranking direto sobre a tabela fato no Athena ou num warehouse
  (Redshift), sem a etapa intermediária em CSV.

## visualização
- **Problema:** gerar a base do dashboard (participação de cada categoria na
  receita, a partir das 3 categorias ranqueadas na amostra) e pelo menos 2
  gráficos que respondam a perguntas de negócio.
- **Escolha:** o estágio `viz` calcula `pct_share` em Python puro, seguindo
  literalmente a fórmula do enunciado em `float`. Os gráficos saem de um script
  separado (`scripts/gerar_graficos.py`) com matplotlib, fora do `run.sh`.
- **Alternativas consideradas:** (1) calcular `pct_share` com `Decimal`; (2)
  gerar os gráficos dentro do estágio `viz`; (3) adicionar matplotlib ao
  `requirements.txt`; (4) um dashboard interativo (HTML ou BI).
- **Por que a escolha:** o enunciado fixa a conta e a formatação
  (`revenue / soma × 100` com `f"{x:.2f}"`), e fazer a mesma conta em `float`
  é o que tem mais chance de bater nos casos de arredondamento no limite. O
  `requirements.txt` define o ambiente da correção; adicionar uma biblioteca
  poderia ser lido como ambiente diferente do pedido, e o estágio `viz` só
  precisa gravar o CSV. Os PNGs entram no repositório, então ninguém precisa
  gerá-los de novo para ler a documentação.
- **Limitações e riscos:** as fatias arredondadas podem não somar 100,00 (na
  amostra somam 100,01). Os gráficos são estáticos e precisam ser regerados
  quando os dados mudam. O script precisa de internet para instalar o
  matplotlib.
- **O que mudaria em outro cenário:** com usuários de negócio consultando
  todo dia, eu ligaria um dashboard (QuickSight ou Superset) direto nas tabelas
  gold no Athena, em vez de PNGs estáticos.

## pipeline integrado
- **Problema:** executar os estágios sobre o diretório bruto (7 arquivos da
  amostra) e consolidar os resultados num único `pipeline_summary.json` com as 7
  chaves do contrato.
- **Escolha:** o estágio chama a função `executar` de cada estágio (`stream`,
  `nosql`, `rdd`, `sql`, `dw`, `ml`, `nlp`) em sequência, cada um gravando sua
  saída num diretório temporário, e monta o resumo lendo essas saídas.
- **Alternativas consideradas:** (1) chamar o `run.sh` de cada estágio como
  subprocesso; (2) reimplementar os cálculos numa única sessão Spark, sem passar
  pelos arquivos; (3) um orquestrador (Airflow, Step Functions).
- **Por que a escolha:** reaproveitar as funções garante que o resumo usa
  exatamente a mesma lógica avaliada em cada estágio, sem duplicar regras. Passar
  pelos arquivos reproduz o encadeamento da correção (`sql` → `dw`) e cada saída
  intermediária pode ser inspecionada. Subprocessos custariam um interpretador
  Python a mais por estágio; reimplementar tudo criaria uma segunda versão das
  regras que poderia divergir. Um orquestrador não roda no container sem rede e
  é excessivo para 7 passos lineares.
- **Limitações e riscos:** os estágios rodam em série; `stream`, `rdd` e `sql`
  abrem e fecham uma sessão Spark cada um (cerca de 14 s no total na amostra).
  Uma falha num estágio interrompe o pipeline inteiro.
- **O que mudaria em outro cenário:** em produção, com dados chegando todo dia, eu
  levaria o encadeamento para um orquestrador (Step Functions ou Airflow) com
  reexecução por etapa, e reaproveitaria uma única sessão Spark entre os estágios.

## api
- **Problema:** servir as saídas do pipeline (4 arquivos, poucas linhas) por HTTP,
  somente leitura, no container sem rede, pronto em até 30 s e atendendo clientes
  concorrentes.
- **Escolha:** `http.server.ThreadingHTTPServer` da biblioteca padrão, com os
  arquivos carregados em memória na inicialização e uma thread por requisição.
- **Alternativas consideradas:** (1) FastAPI com Uvicorn; (2) Flask; (3)
  `HTTPServer` sem threads.
- **Por que a escolha:** o `requirements.txt` não tem framework web e o container
  roda sem rede, então FastAPI ou Flask exigiriam mudar o ambiente pedido. O
  `ThreadingHTTPServer` atende cada requisição numa thread, o que cumpre o
  requisito de concorrência (testado com 100 requisições de 20 clientes
  simultâneos); o `HTTPServer` simples atenderia uma por vez. Como os dados são
  lidos uma vez e nunca alterados, as threads não disputam escrita e não
  precisam de trava. Sobe em cerca de 1 s.
- **Limitações e riscos:** sem validação automática de esquema, sem documentação
  OpenAPI gerada e sem HTTPS; o roteamento é escrito à mão. Uma thread por
  requisição não escala para milhares de conexões simultâneas. Mudanças nos
  arquivos só aparecem reiniciando o serviço.
- **O que mudaria em outro cenário:** com mais endpoints ou tráfego real, eu usaria
  FastAPI (validação e OpenAPI) atrás de um servidor ASGI, lendo direto das
  tabelas gold no Athena com cache, em vez de arquivos locais.

## Nuvem (AWS)

### Alternativa ao recurso bloqueado para criar o bucket
- **Problema:** criar um bucket S3 privado pelo Terraform, que seja esvaziado e
  removido no `destroy`, num Learner Lab cuja SCP bloqueia o recurso
  `aws_s3_bucket`.
- **Escolha:** um `aws_cloudformation_stack` cujo template declara o
  `AWS::S3::Bucket`, com criptografia AES256, bloqueio de acesso público,
  `BucketOwnerEnforced` e `DeletionPolicy: Delete`. O nome sai como `output`
  da pilha. Um `terraform_data` com `local-exec` de destroy roda
  `aws s3 rm --recursive` antes de a pilha ser apagada.
- **Alternativas consideradas:** (1) provider `awscc` (Cloud Control API), com
  o recurso `awscc_s3_bucket`; (2) criar o bucket à mão no console e importá-lo.
- **Por que a escolha:** o bloqueio vale para a chamada do provider `aws`, e
  não para o CloudFormation, que o Lab libera. Assim o bucket continua no
  `plan` e no `destroy` do Terraform, com um único provider, fixado na versão
  5.31.0 que o enunciado pede. Criar à mão quebraria a exigência de recriar
  tudo por comandos. O `plan` passou com 7 recursos.
- **Limitações e riscos:** depende do AWS CLI na máquina que roda o
  `destroy`. As propriedades do bucket ficam num template JSON dentro do
  HCL, e por isso o `validate` não as confere. Se o Lab passar a bloquear o
  CloudFormation, a criação falha.
- **O que mudaria em outro cenário:** numa conta sem a SCP, eu usaria
  `aws_s3_bucket` com `force_destroy = true`, que dispensa o `local-exec`. Se o
  CloudFormation fosse bloqueado, a saída seria o provider `awscc`.

### Definição e propósito de cada camada (`raw`, `silver`, `gold`)
- **Problema:** organizar no S3 cerca de 1 GB de dados de 4 fontes, com
  formatos diferentes (JSONL, JSON de várias linhas e Parquet), de modo que
  seja possível reprocessar, auditar e consultar.
- **Escolha:** `raw/` guarda os arquivos do gerador sem nenhuma alteração,
  um por pasta (`raw/events_jsonl/`). `silver/` tem os dados tipados e
  validados em Parquet, com eventos particionados por `ano_mes`. `quarentena/`
  guarda os rejeitados com o motivo. `gold/` guarda as tabelas de negócio
  agregadas, que o crawler cataloga e o Athena consulta.
- **Alternativas consideradas:** (1) duas camadas, raw e gold, com a validação
  e a agregação num passo só; (2) converter para Parquet já na ingestão.
- **Por que a escolha:** com a raw intacta, sempre dá para reprocessar quando
  uma regra muda. A silver separa "o dado está certo" de "o que o negócio
  pergunta", e qualquer gold nova parte dela sem validar de novo. Em Parquet,
  a silver de eventos ocupa 26% do JSON (33,6 MB contra 130 MB, medido com
  1 milhão de eventos). Uma pasta por arquivo na raw evita que o Athena
  misture JSON e Parquet na mesma tabela.
- **Limitações e riscos:** os dados ficam guardados duas vezes (raw e silver):
  no cenário de 1 TB por base, a raw custa US$ 94 por mês. A gold é
  regravada por inteiro a cada execução.
- **O que mudaria em outro cenário:** com carga diária, eu gravaria a raw por
  data de chegada e processaria só as partições novas. Com muitos leitores
  e atualizações, usaria um formato de tabela como Iceberg na silver.

### Regras de validação da silver e tratamento dos rejeitados
- **Problema:** garantir tipos, ausência de nulos, `event_id` único,
  `event_type` no domínio e preço válido, sem perder os registros ruins.
- **Escolha:** ler a raw com todas as colunas como texto e validar em ordem
  (nulo → tipo → regras de negócio → duplicidade). Cada registro recebe o
  primeiro motivo encontrado. Os rejeitados vão para `quarentena/` com os
  valores originais, o `motivo` e `rejeitado_em`. Detalhes em
  `aws-lab/REGRAS_SILVER.md`.
- **Alternativas consideradas:** (1) ler com o esquema tipado e o modo
  `DROPMALFORMED`; (2) descartar os inválidos sem guardar; (3) uma coluna de
  flag na própria silver.
- **Por que a escolha:** se o Spark tipar na leitura, `"abc"` em `user_id`
  vira nulo e o motivo real se perde; lendo como texto, o teste diferencia
  `nulo:user_id` de `tipo_invalido:user_id`. A duplicidade só considera
  registros já válidos, então um `event_id` cuja primeira ocorrência tem preço
  inválido mantém a segunda (caso coberto em `tests/test_job_etl.py`). Também
  rejeito `produto_inexistente`, porque um evento sem produto sumiria em
  silêncio na junção da gold. Os 5 testes com dados sujos passam.
- **Limitações e riscos:** o gerador produz dados limpos (0 rejeitados em
  1 milhão de eventos), então as regras só foram exercitadas com dados
  injetados. Só o primeiro motivo é guardado. A janela de duplicidade
  embaralha todos os eventos pelo `event_id`, que é o passo mais caro do job.
- **O que mudaria em outro cenário:** com taxa de rejeição alta, eu guardaria a
  lista de todos os motivos e criaria um alerta por limite (por exemplo,
  mais de 1% na quarentena interrompe a gold).

### Escolha das tabelas gold
- **Problema:** entregar ao menos 2 tabelas de negócio, uma delas a receita por
  categoria com a mesma regra do estágio `sql`.
- **Escolha:** `receita_por_categoria` (soma de `price` dos eventos `purchase`
  por categoria, em `decimal(18,2)`) e `funil_por_categoria` (visualizações,
  carrinhos, compras, receita e taxa de conversão).
- **Alternativas consideradas:** (1) receita por usuário (como o `rdd`); (2) uma
  tabela de fato no grão do evento, já ligada às dimensões.
- **Por que a escolha:** a receita usa a mesma regra do estágio `sql`, e a
  conferência local com 100 mil eventos deu valores idênticos, centavo a
  centavo, nas 5 categorias (`executar_local.sh` falha se divergir). O funil
  responde à pergunta analítica do modelo dimensional (conversão por
  categoria) e mostra onde a receita se perde: com 100 mil eventos, a
  conversão vai de 15,64% (livros) a 16,88% (eletrônicos). As duas tabelas
  têm 5 linhas, e a consulta no Athena paga só o mínimo de 10 MB.
- **Limitações e riscos:** são agregados sem tempo, então não mostram
  tendência. A taxa de conversão compara contagens de eventos, não sessões
  de usuários.
- **O que mudaria em outro cenário:** se o painel precisasse de séries
  temporais, eu adicionaria o mês ao grão das duas tabelas, particionando a
  gold por `ano_mes`.

### Tipo e número de workers do job
- **Problema:** dimensionar o Glue Job para o dataset em escala (cerca de 835 MB
  de entrada processada) dentro da cota do Lab e de uma sessão de 4 h.
- **Escolha:** G.1X (1 DPU, 4 vCPU e 16 GB por worker) com 2 workers, o
  mínimo do tipo, como variável `glue_workers`.
- **Alternativas consideradas:** (1) G.2X (32 GB); (2) mais workers G.1X;
  (3) worker Standard.
- **Por que a escolha:** medi o job localmente com 12 vCPU: 47 s para
  1 milhão de eventos, ou 0,63 MB/s por vCPU depois de descontar a partida.
  Com um executor de 4 vCPU, o dataset completo leva cerca de 6 min, longe
  do timeout de 60 min. Nenhum passo precisa de 32 GB, porque o cache usa
  memória e disco. O custo é por DPU-hora, e mais workers só encurtam o tempo.
- **Limitações e riscos:** a extrapolação supõe que um vCPU do Glue rende como
  o local e que o job escala linearmente. A leitura do S3 pode ser mais lenta
  que a do SSD. Com só um executor, uma falha de worker atrasa tudo.
- **O que mudaria em outro cenário:** no cenário de 1 TB por base (348,9 DPU-h
  por execução), eu usaria cerca de 90 workers G.1X para terminar em cerca de
  4 h, ou o modo Flex se a carga não tivesse prazo.

### Organização física dos dados comparada no Athena
- **Problema:** mostrar como o formato e o layout da mesma tabela mudam o
  volume escaneado (que é o que o Athena cobra) e o tempo de consulta.
- **Escolha:** comparar a tabela de eventos como JSON Lines na raw, sem
  partição, e como Parquet na silver, particionado por `ano_mes`, com a mesma
  pergunta (compras e receita de um mês), em
  `aws-lab/scripts/sql/comparacao.sql`.
- **Alternativas consideradas:** (1) particionar por dia; (2) Parquet sem
  partição contra Parquet particionado; (3) particionar por `event_type`.
- **Por que a escolha:** o JSON contra o Parquet particionado isola os dois
  efeitos que mais pesam no custo, a poda de partição e a leitura colunar,
  e as duas versões já existem no pipeline sem gerar dados extras. Escolhi
  partição mensal e não diária porque os 5 milhões de eventos (um por
  minuto) cobrem cerca de 9,5 anos: são cerca de 115 pastas de cerca de
  1,5 MB, contra cerca de 3.500 pastas de cerca de 50 KB por dia, e arquivos
  pequenos demais pioram o Athena. `event_type` tem só 3 valores e não
  separaria bem os dados.
- **Limitações e riscos:** a partição só ajuda consultas que filtram por mês.
  Uma pergunta por produto lê todas as partições, embora só as colunas usadas.
  Os números do Athena dependem da execução no Lab (seção 3 do `nuvem.md`).
- **O que mudaria em outro cenário:** se a maioria das consultas filtrasse por
  categoria ou produto, eu ordenaria os arquivos por essa coluna dentro da
  partição, para o Parquet pular blocos pelas estatísticas de mínimo e
  máximo.
