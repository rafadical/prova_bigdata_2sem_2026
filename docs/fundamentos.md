# Fundamentos de Big Data na MercadoFacil

Os números deste documento foram medidos nos dados do `gerar_dados.py`
(`--seed 42`): a **amostra** (`data/amostra`) e o **dataset em escala**
(`--modo escala`, 5.000.000 de eventos), sempre no container do projeto.

## 1. Características que fazem disso um problema de Big Data

Usei os **5 Vs**, mas cada um com uma métrica que dá para medir nos dados, e
com honestidade sobre onde o dataset gerado ainda não é "grande".

| V | Métrica escolhida | Amostra | Escala | Por que essa métrica |
|---|---|---|---|---|
| **Volume** | bytes por base e linhas | 60 eventos; 26,5 KiB no total | 5.000.000 eventos, 250.000 produtos, 1.250.000 reviews; **938,7 MiB** no total, sendo 623,7 MiB só do `events.jsonl` | o volume decide se cabe numa máquina e quanto custa guardar e ler |
| **Variedade** | formatos e grau de estrutura | 4 formatos | JSON Lines (eventos e reviews), JSON de várias linhas (catálogo), Parquet (eventos, produtos e features) e TXT (títulos); dados estruturados (eventos), semiestruturados (catálogo) e texto livre (1,25 milhão de reviews, 5,67 palavras em média) | cada formato exige um leitor e uma validação diferentes; o texto precisa de NLP |
| **Velocidade** | eventos por unidade de tempo (`ts`) | 60 eventos em 1 h | 1 evento por minuto, 1.440 por dia, de 01/01/2024 a 04/07/2033 (3.472 dias) | mede a pressão para processar em fluxo, e não só em lote |
| **Veracidade** | nulos, duplicatas, valores fora do domínio | 0 / 0 / 0 | 0 nulos, 0 `event_id` duplicados, 0 preços ≤ 0; só **50 usuários**, com cerca de 100.000 eventos cada | dado errado gera receita errada; a camada silver existe para isso |
| **Valor** | receita e conversão | receita de 1.816,26; 6 compras em 60 eventos | receita de **127.579.287,65**; 500.338 compras para 3.002.011 visualizações (**16,67%**) | é o que justifica o custo da plataforma |

**Leitura crítica dos números**
- **Volume:** 938,7 MiB ainda cabem na memória de um notebook. O que torna o
  problema de Big Data é o **crescimento**. O `nuvem.md` estima o cenário de
  1 TB por base, em que só o processamento já leva 348,9 DPU-hora por
  execução, cerca de 15 dias numa única máquina de 4 vCPU. A arquitetura foi
  desenhada para esse cenário, e não para o volume atual.
- **Variedade** é a característica mais forte já hoje: o mesmo pipeline lê 4
  formatos e mistura números, catálogo e texto livre.
- **Velocidade:** 1 evento por minuto é baixo para um e-commerce real. O
  estágio `stream` mostra o processamento em fluxo, mas o ritmo do gerador
  não exige isso. Num e-commerce real, os picos (como uma Black Friday)
  exigiriam.
- **Veracidade:** o gerador produz dados limpos, então as regras da silver
  foram testadas com dados sujos injetados (`tests/test_job_etl.py`). Ao
  mesmo tempo, o dado tem sinais de ser **sintético**: 50 usuários com cerca
  de 100.000 eventos cada, categorias e classes de sentimento em proporções
  quase iguais, e reviews tiradas de poucas frases-modelo (48 palavras
  distintas em 1,25 milhão de textos). Conclusões sobre comportamento de
  clientes devem ser tiradas com cuidado (ver `analise.md`).

## 2. Estratégia de escalabilidade

**Escolha: escalabilidade horizontal com processamento distribuído (Spark),
armazenamento em objeto (S3) separado da computação, e dados em Parquet
particionado.** O mesmo código PySpark roda no meu container (`local[*]`) e
no Glue com N workers; para crescer, aumenta-se o número de workers, e não o
tamanho de uma máquina.

**Por que, com os dados da MercadoFacil**
- **Volume:** o dataset em escala já passa do que é confortável em memória
  numa máquina só (seção 1). No cenário de 1 TB por base, a conta do
  `nuvem.md` dá 348,9 DPU-hora por execução: cerca de 15 dias numa máquina
  de 4 vCPU, ou cerca de 4 h com 90 workers G.1X, pelo mesmo custo por
  DPU-hora.
- **Separar armazenamento e computação:** o S3 guarda os dados de forma
  barata e durável; o Glue só existe enquanto o job roda (cobrado por
  segundo), e o Athena só cobra o que lê. Não há cluster ocioso.
- **Medido:** o job local escalou de forma praticamente linear: o tempo
  marginal foi de cerca de 20 s por 900 mil eventos (0,63 MB/s por vCPU).
- **Formato:** o Parquet ocupa 26% do JSON de eventos (medido) e, com a
  partição por `ano_mes`, uma consulta de um mês lê cerca de 1/115 dos dados.

**Trade-offs**
| Ganho | Custo |
|---|---|
| cresce quase sem limite adicionando workers | o *shuffle* (a janela de duplicidade por `event_id`, o `groupBy` da gold) cruza a rede entre os workers e não escala de forma perfeitamente linear |
| paga só o tempo de uso | o Glue leva minutos para iniciar; para poucos MB, uma máquina só (pandas) é mais rápida |
| tolerância a falhas: uma tarefa que falha é refeita em outro worker | mais peças para operar (Terraform, catálogo, permissões) e depurar em ambiente distribuído é mais difícil |
| armazenamento barato e ilimitado no S3 | o S3 tem latência maior que o disco local, e arquivos pequenos demais pioram a leitura. Por isso a partição é mensal, e não diária |

**Alternativas consideradas**
- **Vertical (uma máquina maior):** mais simples, mas tem teto físico, e uma
  única falha para tudo. Serve para a amostra, e é o que a API e os estágios
  em pandas fazem.
- **Cluster Hadoop/EMR permanente:** mais controle, mas paga as máquinas
  mesmo ociosas e exige operar o cluster, o que não compensa para cargas em
  lote periódicas.

**Onde a estratégia mudaria:** com dados chegando de forma contínua, eu
trocaria a recarga em lote por processamento incremental (Structured
Streaming lendo de um Kafka, como no estágio `stream`), gravando só as
partições novas.

## 3. Riscos éticos e de privacidade

**Norma:** Lei Geral de Proteção de Dados (LGPD, Lei 13.709/2018). Ela vale para
qualquer dado que identifique uma pessoa natural ou possa identificá-la.
O dataset é sintético, mas a plataforma é desenhada para dados reais de
clientes.

| Dado | Por que exige cuidado | Base na LGPD |
|---|---|---|
| `user_id` nos eventos | pseudônimo: ligado ao cadastro, identifica o cliente. A sequência de `view`, `add_to_cart` e `purchase` com `ts` revela hábitos, horários e poder de compra | dado pessoal (art. 5º, I). Só o dado anonimizado sai da lei (art. 12); o pseudonimizado (definido no art. 13, § 4º) continua pessoal |
| histórico de compras (`product_id`, `category`, `price`) | uma categoria pode revelar saúde, religião ou orientação (por exemplo, livros ou produtos específicos) | pode gerar inferência de **dado pessoal sensível** (art. 5º, II, e art. 11) |
| texto das reviews | texto livre: o cliente pode escrever nome, telefone, endereço ou problema de saúde | dado pessoal, com risco de sensível |
| perfil e modelo de conversão (`user_bucket` e previsão de compra) | decisões automatizadas sobre o cliente (preço, oferta) | direito de revisão de decisão automatizada (art. 20) |

**Princípios que guiam as medidas** (art. 6º): finalidade, necessidade
(minimização), segurança e transparência.

**Medidas que eu adotaria**
1. **Minimização na silver e na gold:** a gold só tem agregados por categoria,
   sem `user_id`, e o painel e a API só servem a gold. O `user_id` fica
   restrito à silver.
2. **Pseudonimização forte:** trocar o `user_id` por um hash com segredo
   (HMAC), com a chave fora do lago, num cofre como o Secrets Manager. Isso
   permite as análises por usuário sem expor o cadastro.
3. **Reviews:** antes da silver, mascarar e-mails, telefones e CPFs no texto
   com expressões regulares; publicar só o sentimento agregado.
4. **Acesso mínimo:** roles separadas para o job, o crawler e quem consulta
   (seção 4 do `aws-lab/nuvem.md`). Bucket privado, com bloqueio de acesso
   público e criptografia em repouso (já configurados no Terraform).
5. **Retenção:** apagar a raw e a quarentena depois de um prazo definido
   (regra de *lifecycle* do S3), atendendo ao término do tratamento (art. 15
   e 16) e ao direito de eliminação (art. 18, VI).
6. **Transparência e revisão:** informar na política de privacidade o uso para
   recomendação e conversão, e permitir revisão humana de uma decisão
   automatizada (art. 20).
7. **Ética do modelo:** não usar categorias sensíveis como feature e verificar
   se a previsão trata grupos de usuários de forma desigual antes de
   aplicá-la a preço ou oferta.

## HDFS: blocos e espaço bruto do `events.jsonl` em escala

**Dados:** `events.jsonl` com 653.947.457 bytes (623,65 MiB), medido no arquivo
gerado. Bloco de 128 MiB (134.217.728 bytes) e fator de replicação 3.

**Blocos**
```
653.947.457 ÷ 134.217.728 = 4,87  →  arredonda para cima: 5 blocos
  4 blocos cheios de 128 MiB      = 536.870.912 bytes
  1 último bloco com o restante   = 653.947.457 − 536.870.912 = 117.076.545 bytes (111,65 MiB)
```

**Espaço bruto no cluster**
```
653.947.457 bytes × 3 réplicas = 1.961.842.371 bytes ≈ 1.870,96 MiB ≈ 1,83 GiB
5 blocos × 3 réplicas = 15 cópias de bloco, espalhadas pelos DataNodes
```
O último bloco ocupa só os 111,65 MiB que tem, e não 128 MiB: o HDFS não
preenche o espaço que falta. Por isso o espaço bruto é 3 × o tamanho do
arquivo, e não 15 × 128 MiB (= 1.920 MiB).

**O que cada parâmetro garante**
- **Tamanho do bloco (128 MiB):** define a unidade de distribuição e de
  paralelismo. Cada bloco vira, em geral, uma tarefa de *map* que roda no nó
  onde o bloco está (localidade de dados), então este arquivo pode ser lido
  por até 5 tarefas em paralelo. Blocos grandes mantêm pequeno o número de
  entradas no NameNode, que guarda em memória os metadados de cada bloco, e
  diminuem o custo de busca no disco. Blocos pequenos demais sobrecarregariam
  o NameNode; grandes demais reduziriam o paralelismo.
- **Fator de replicação (3):** garante **tolerância a falhas e
  disponibilidade**. Cada bloco existe em 3 DataNodes (na política padrão,
  um no rack local e dois em outro rack), então o arquivo sobrevive à perda
  de até 2 nós, ou de um rack inteiro. O NameNode recria as réplicas
  perdidas automaticamente. A réplica extra também dá mais opções de leitura
  local para o *scheduler*. O custo é triplicar o armazenamento: 1,83 GiB
  para um arquivo de 0,61 GiB.

**Comparação com a nuvem:** no S3, a durabilidade é garantida pelo serviço e o
preço é cobrado sobre o tamanho lógico (623,65 MiB), sem multiplicar por 3.
O "bloco" equivalente é a divisão da leitura em partes (*splits*) de cerca
de 128 MB que o Spark faz.
