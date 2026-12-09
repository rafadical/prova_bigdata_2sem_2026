# Planejamento do projeto: plataforma de dados da MercadoFacil

## Problema de negócio
A MercadoFacil gera eventos de navegação (view, add_to_cart, purchase), mantém
um catálogo de produtos e recebe reviews em texto livre. Hoje esses dados estão
espalhados em arquivos brutos (JSONL, JSON, Parquet, TXT) e não respondem a
perguntas básicas: quais categorias geram mais receita, quem compra, se uma
visita vira compra e o que os clientes acham dos produtos.

## Objetivos (mensuráveis)
1. Executar os 11 estágios via `./run.sh` no container, com código de saída 0
   e saídas idênticas ao contrato (schema, ordenação, 2 casas decimais).
2. Processar o dataset em escala (5 milhões de eventos) na AWS com Glue até
   `SUCCEEDED`, gerando silver com quarentena e 2 tabelas gold.
3. Consultar a gold no Athena e comparar duas organizações físicas pelo volume
   escaneado (MB) e pelo tempo (s).
4. Servir os resultados numa API local que fique pronta em menos de 30 s.
5. Ter testes próprios para cada regra de negócio do enunciado.

## Dados e fontes
| Fonte | Formato | Amostra | Uso |
|---|---|---|---|
| events | JSONL / Parquet | 60 linhas | stream, rdd, sql, pipeline |
| products | JSON / Parquet | 10 produtos | nosql, sql |
| reviews | JSONL | 15 linhas | nlp |
| titles | TXT | 10 linhas | wordcount |
| features | Parquet | 1 linha por evento | ml |

Todos vêm do `gerar_dados.py` (seed 42). A amostra fica intacta; a escala é
gerada em `aws-lab/data/escala` e não é versionada.

## Ferramentas de Big Data
| Tema | Ferramenta | Por quê |
|---|---|---|
| MapReduce | Python puro com etapas map → shuffle → reduce explícitas | mostra o paradigma sem precisar de cluster Hadoop no container |
| Streaming | Spark Structured Streaming (fonte de arquivos) | o container não tem rede, e Kafka exigiria um broker |
| NoSQL | modelo de documentos (JSON) com agregação | um produto já é um documento autocontido |
| Processamento | PySpark 3.5.1 (RDD e SQL) | exigido pelo tema; o mesmo código escala no Glue |
| ML | scikit-learn DecisionTree | configuração fixada no enunciado |
| API | `http.server.ThreadingHTTPServer` (biblioteca padrão) | sem dependência externa e com requisições concorrentes |
| Nuvem | Terraform 5.31.0, S3, Glue 4.0, Crawler, Athena | stack pedida e disponível no Learner Lab |
| Ambiente | Docker (python:3.10-slim + JDK 17) | reproduz o ambiente da correção |

## Arquitetura
![Arquitetura](img/arquitetura.png)

Camadas: **origem** (arquivos gerados) → **raw** (cópia sem alteração) →
**silver** (Parquet tipado, validado, quarentena) → **gold** (tabelas de
negócio) → **consumo** (Athena, CSVs do pipeline, API e gráficos).
Local (container): os 11 estágios, o job Glue em modo local e a API.
Nuvem (AWS us-east-1): S3, Glue Job, Crawler, Data Catalog e Athena.

## Riscos
| Risco | Impacto | Mitigação |
|---|---|---|
| Quebra de linha CRLF no `run.sh` (Windows) | nenhum estágio executa | `.gitattributes` com `*.sh eol=lf` e teste no container |
| Sessão do Learner Lab expira (cerca de 4 h) | job interrompido | testar com `--volume` pequeno e `destroy` ao fim de cada sessão |
| `aws_s3_bucket` bloqueado por SCP | infra não sobe | recurso alternativo, justificado em `nuvem.md` |
| Diferença de casas decimais ou ordenação | perde 50% do estágio | testes próprios comparando com o contrato |
| Credencial versionada por engano | vazamento | `.gitignore` do aws-lab e revisão antes de cada commit |

## Cronograma
| Etapa | Entregável |
|---|---|
| 1 | planejamento, Dockerfile, run.sh |
| 2 | wordcount, stream, nosql, rdd, sql |
| 3 | ml, nlp, dw, viz, pipeline |
| 4 | api e testes |
| 5 | Terraform, job local, execução na AWS |
| 6 | documentação final e revisão da arquitetura |

## O que mudou em relação ao planejado

| Planejado | O que aconteceu | Por quê |
|---|---|---|
| Container com Python, JDK e Spark funcionando direto | precisei das variáveis `SPARK_LOCAL_IP` e `SPARK_LOCAL_HOSTNAME` no `Dockerfile` | sem rede, o Java não resolvia o nome do container e o Spark não iniciava. O problema apareceu no primeiro teste da etapa 1 |
| raw = "cópia sem alteração", sem layout definido | um arquivo por pasta (`raw/events_jsonl/`, `raw/products_json/` e assim por diante) | o Athena cria uma tabela por pasta; com tudo junto, a tabela de eventos em JSON misturaria Parquet e TXT, e a comparação de organização física não seria possível |
| silver = "Parquet tipado, validado, quarentena", com as regras do enunciado | acrescentei `ts_invalido`, `produto_inexistente` e `rating_fora_da_faixa` | um evento com produto que não existe some em silêncio na junção da gold. Também passei a ler a raw como texto, para separar "nulo" de "tipo inválido" |
| silver sem organização física definida | partição por **mês** (`ano_mes`) | com um evento por minuto, os 5 milhões de eventos cobrem cerca de 9,5 anos: por dia seriam cerca de 3.500 pastas de cerca de 50 KB |
| gold = "tabelas de negócio", sem dizer quais | **receita por categoria** (exigida) e **funil por categoria** | o funil responde à pergunta do modelo dimensional (conversão por categoria) e foi conferida junto com a receita contra o estágio `sql` |
| (não planejado) estimativa de custo | preços tirados da AWS Price List API | as páginas não exibem as tabelas de preço sem JavaScript; a API é a fonte oficial e traz a data de publicação |
| cronograma de 6 etapas em sequência | as etapas 1 a 4 saíram na ordem; a 5 (nuvem) foi feita antes da documentação final, e a execução no Lab ficou por último | a nota base da Parte B não depende da AWS, então primeiro deixei tudo testado localmente e só depois gastei as horas do Lab |

**Desenho de arquitetura:** a versão final (`img/arquitetura.png`, com a fonte
editável em `img/arquitetura.excalidraw`, gerada por
`scripts/desenhar_arquitetura.py`) acrescenta ao plano inicial a
**quarentena** ao lado da silver, o **job local** que roda o mesmo `job.py` do
Glue, e a leitura da **silver pelo Athena** para comparar as organizações
físicas.
