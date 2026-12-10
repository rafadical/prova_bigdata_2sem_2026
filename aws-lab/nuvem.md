# Nuvem (AWS Academy Learner Lab, us-east-1)

Pipeline: dataset em escala → `raw/` no S3 → Glue Job (`aws-lab/job/job.py`) →
`silver/` + `quarentena/` → `gold/` → crawler → Athena. Infra em
`aws-lab/infra/` (Terraform, provider `aws` 5.31.0). Regras da silver em
`aws-lab/REGRAS_SILVER.md`.

| Recurso | Nome | Para quê |
|---|---|---|
| Pilha CloudFormation com `AWS::S3::Bucket` | variável `nome_bucket` | bucket privado do lago (raw, silver, quarentena, gold, script, resultados do Athena) |
| `aws_s3_object` | `scripts/job.py` | script do job, reenviado quando o arquivo muda (`etag`) |
| `aws_glue_catalog_database` | `mercadofacil_gold` | banco das tabelas gold |
| `aws_glue_job` | `mercadofacil-etl` | `glueetl`, Glue 4.0, G.1X × 2, LabRole por ARN |
| `aws_glue_crawler` | `mercadofacil-gold-crawler` | cria as tabelas a partir de `s3://<bucket>/gold/` |
| `aws_athena_workgroup` | `mercadofacil-consultas` | consultas, com resultados em `s3://<bucket>/athena-resultados/` |
| `terraform_data` | `esvaziar_bucket` | no `destroy`, esvazia o bucket antes de a pilha apagá-lo |

## 1. Reprodução

Comandos no **Git Bash**, na raiz do repositório. Pré-requisitos: Docker,
Terraform ≥ 1.5 e AWS CLI v2.

```bash
# 0. Credenciais do Lab (AWS Details → Show), coladas em ~/.aws/credentials,
#    e região padrão em ~/.aws/config:
#      [default]
#      region = us-east-1
aws sts get-caller-identity                                  # evidência 1

# 1. Imagem e testes (Parte A + job), sem rede
docker build -t prova-bigdata .
docker run --rm --network none prova-bigdata python3 -m pytest -q

# 2. Job local sobre volume pequeno (gera os dados, roda e confere com o estágio sql)
docker run --rm prova-bigdata bash aws-lab/scripts/executar_local.sh 100000

# 3. Dataset em escala em aws-lab/data/escala (não versionado).
#    Primeiro um volume pequeno; depois repita sem --volume (5 milhões de eventos).
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W)/aws-lab/data:/saida" prova-bigdata \
    python3 gerar_dados.py --modo escala --seed 42 --volume 300000 --saida /saida/escala

# 4. Infra. O terraform.tfvars não é versionado: copie o exemplo e preencha
#    o ARN da LabRole (número da conta do passo 0) e um nome de bucket único.
cp aws-lab/infra/terraform.tfvars.example aws-lab/infra/terraform.tfvars
terraform -chdir=aws-lab/infra init
terraform -chdir=aws-lab/infra fmt -check
terraform -chdir=aws-lab/infra validate
terraform -chdir=aws-lab/infra plan
terraform -chdir=aws-lab/infra apply                         # evidência 2

# 5. Envio da raw, sem alteração                              (evidência 3)
bash aws-lab/scripts/enviar_raw.sh aws-lab/data/escala

# 6. Glue Job até SUCCEEDED e, em seguida, o crawler da gold    (evidência 4)
bash aws-lab/scripts/rodar_job.sh

# 7. Consultas no Athena                                     (evidência 5)
bash aws-lab/scripts/athena.sh aws-lab/scripts/sql/gold.sql
bash aws-lab/scripts/athena.sh aws-lab/scripts/sql/comparacao.sql   # seção 3

# 8. Ao fim de CADA sessão de trabalho                       (evidência 6)
terraform -chdir=aws-lab/infra destroy
```

Se `job.py` mudar, `terraform apply` reenvia o script. A consulta da
comparação usa o mês `2024-06`, que existe a partir de cerca de 220 mil
eventos (o gerador começa em 2024-01-01 com um evento por minuto).

## 2. Custo e dimensionamento

### Dimensionamento do job no Lab
**G.1X × 2 workers** (1 DPU cada, 4 vCPU e 16 GB): o menor número que o G.1X
aceita, um driver e um executor.

- Medição local, no container, com 12 vCPU: 100 mil eventos em 27 s e
  1 milhão em 47 s. A diferença dá 7,5 MB/s de entrada JSON, ou
  **0,63 MB/s por vCPU**. Os cerca de 25 s fixos são a partida do Spark.
- O dataset completo (5 milhões de eventos) tem cerca de 835 MB de entrada
  processada. Com os 4 vCPU de um executor, a estimativa era de cerca de 6 min
  de processamento, mais a partida do Glue.
- **Medido no Lab (09/12/2026):** o job terminou com SUCCEEDED em **172 s** e,
  numa segunda rodada para as evidências, em **154 s** (2 DPU, G.1X × 2), com os
  5 milhões de eventos; com 300 mil, em 94 s. Cada rodada custa cerca de
  0,09 DPU-hora, ou **US$ 0,04**. O Glue foi cerca de 2 vezes
  mais rápido que a estimativa local (cerca de 1,2 MB/s por vCPU, contra 0,63).
  A estimativa de 1 TB abaixo mantém a taxa local, mais conservadora: com a
  taxa medida, o custo do job cairia para cerca da metade.
- O G.2X (32 GB) não se justifica: o maior passo é a janela de duplicidade por
  `event_id`, que no dataset completo tem cerca de 650 MB e cabe no G.1X,
  e o cache usa memória e disco.
- Mais workers encurtariam a execução, mas cada um custa DPU-hora e o Lab
  tem cota limitada. Para o volume do Lab, 2 basta.

### Cenário: 1 TB por base (eventos, produtos, reviews e features)

**Preços** (`us-east-1`, sob demanda), consultados em **08/12/2026** na
[AWS Price List API](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/index.json),
a fonte oficial em JSON dos preços públicos. O documento de cada serviço
informa a data da sua publicação:

| Serviço | Item | Preço | Publicação |
|---|---|---|---|
| S3 | Standard, primeiros 50 TB/mês | US$ 0,023 por GB-mês | 29/11/2026 |
| S3 | PUT, COPY, POST, LIST | US$ 0,005 por 1.000 | 29/11/2026 |
| S3 | GET e demais | US$ 0,0004 por 1.000 | 29/11/2026 |
| S3 | transferência de entrada da internet | grátis (página de preços do S3) | — |
| Glue | job ETL (Glue 4.0) | US$ 0,44 por DPU-hora, cobrado por segundo, mínimo de 1 min | 01/12/2026 |
| Glue | crawler | US$ 0,44 por DPU-hora | 01/12/2026 |
| Glue | Data Catalog | 1 milhão de objetos e 1 milhão de requisições grátis por mês; depois US$ 1 por 100 mil objetos e US$ 1 por milhão de requisições | 01/12/2026 |
| Athena | consulta SQL | US$ 5,00 por TB escaneado, mínimo de 10 MB por consulta; DDL e consultas com falha não são cobradas | 01/12/2026 |
| CloudWatch | logs, ingestão (classe Standard) | US$ 0,50 por GB | 08/12/2026 |
| CloudWatch | logs, armazenamento | US$ 0,03 por GB-mês | 08/12/2026 |

O mínimo de 1 min do job e as regras do Athena estão nas páginas de preços
[do Glue](https://aws.amazon.com/glue/pricing/) e
[do Athena](https://aws.amazon.com/athena/pricing/).

**Premissas**
- 1 TB = 1.024 GB. As 4 bases ficam na raw. O job processa 3 delas (eventos,
  produtos e reviews); `features` só é armazenada.
- **Uma execução completa por mês** (recarga mensal da base) e retenção da
  raw e da silver por tempo indeterminado.
- Vazão extrapolada **linearmente** da medição local (0,63 MB/s por vCPU),
  supondo que um vCPU do Glue rende como um do meu computador. Ler do S3 em
  vez de do SSD local pode deixar o job mais lento, por isso esse é o maior
  ponto de incerteza.
- Compressão medida localmente (JSON → Parquet snappy): eventos 0,258,
  reviews 0,114 e produtos 0,168.
- Envio com o AWS CLI em partes de 8 MB (o padrão do multipart).
- Crawler com 2 DPU por 10 min. A página não mostra o mínimo cobrado, então
  essa duração é premissa minha.
- Athena: 1.000 consultas por mês na gold (cada uma paga o mínimo de 10 MB) e
  100 consultas exploratórias por mês na silver, filtrando um mês (cerca de
  2,3 GB cada).
- CloudWatch: 2 GB de log por execução.

**Conta**

| Etapa | Conta | US$ por mês |
|---|---|---|
| S3, raw | 4 × 1.024 GB × 0,023 | 94,21 |
| S3, silver | 1.024 GB × (0,258 + 0,114 + 0,168) = 552 GB × 0,023 | 12,71 |
| S3, gold e quarentena | alguns KB | ~0,00 |
| Glue Job | 3 × 1.048.576 MB ÷ 0,626 MB/s/vCPU = 1.396 vCPU-h ÷ 4 = **348,9 DPU-h** × 0,44 | **153,51** |
| Escrita da silver | cerca de 50 mil objetos × 0,005/1.000 | 0,25 |
| Leitura da raw pelo job | 3 TB ÷ 128 MB = 24.576 GET × 0,0004/1.000 | 0,01 |
| Crawler | 2 DPU × 10/60 h × 0,44 | 0,15 |
| Data Catalog | 1 banco, 4 tabelas e cerca de 115 partições (menos de 1 milhão) | 0,00 |
| Athena, gold | 1.000 × 10 MB = 0,0095 TB × 5 | 0,05 |
| Athena, silver | 100 × 2,30 GB = 0,224 TB × 5 | 1,12 |
| CloudWatch Logs | 2 GB × 0,50 + 2 GB × 0,03 | 1,06 |
| **Total recorrente** | | **≈ 263,06** |
| Envio inicial da raw (uma vez) | 4 × 1.048.576 MB ÷ 8 MB = 524.288 PUT × 0,005/1.000 | 2,62 |
| **Primeiro mês** | | **≈ 265,68** |

Para terminar em cerca de 4 h, o job precisaria de cerca de **90 workers G.1X**
(348,9 DPU-h ÷ 90 ≈ 3,9 h). O custo é o mesmo, porque é cobrado por
DPU-hora, e o `timeout` teria de subir para cerca de 300 min.

**O que domina:** o Glue Job (58% do total) e o armazenamento da raw em JSON
(36%). Se o job rodasse todo dia sobre a base inteira, o Glue passaria a
US$ 4.605 por mês (30 × 153,51).

**O que eu mudaria para reduzir**
1. **Processar só o que chegou** (incremental, por partição `ano_mes` ou com
   *job bookmarks*) em vez de reprocessar o TB inteiro: o custo do Glue cai
   na proporção dos dados novos.
2. **Versão do Glue:** o Glue 6.0+ custa US$ 0,308 por DPU-h (−30%, ou
   US$ 107,46 por execução) e o modo **Flex**, para cargas sem urgência,
   US$ 0,29 (US$ 101,18). O enunciado fixa o Glue 4.0.
3. **Raw mais barata:** depois que a silver é gerada, a raw quase não é lida.
   Uma regra de *lifecycle* para uma classe de acesso infrequente, ou
   compressão gzip na ingestão, reduz os US$ 94,21.
4. **Athena só sobre Parquet particionado:** uma única consulta que varre o
   JSON da raw (1 TB) custa US$ 5,00. A mesma pergunta na silver,
   filtrando um mês, custa cerca de US$ 0,011 (seção 3).

## 3. Organização física dos dados

A mesma tabela, **eventos**, em duas organizações, com a mesma pergunta
(compras e receita de um mês), em `aws-lab/scripts/sql/comparacao.sql`:

| | A) `raw_eventos` | B) `silver_eventos` |
|---|---|---|
| Formato | JSON Lines, texto | Parquet colunar, snappy |
| Layout | um arquivo, sem partição | particionado por `ano_mes` |
| Filtro do mês | `date_format(from_unixtime(ts))`, calculado linha a linha | `ano_mes = '2024-06'`, poda de partição |
| Volume escaneado (Athena) | 653.966.625 B (623,7 MiB), o arquivo inteiro | **194.902 B (190,3 KiB)** |
| Tempo de execução (Athena) | 1.580 ms | **507 ms** |
| Resultado | 4.297 compras, receita 1088938.7899999989 | 4.297 compras, receita 1088938.79 |

**Resultado medido no Athena (09/12/2026, 5 milhões de eventos):** A leu o
`events.jsonl` inteiro, 623,7 MiB, porque o JSON não tem índice nem partição
e o Athena precisa interpretar todas as linhas para avaliar o filtro. B leu
só a pasta `ano_mes=2024-06` (1 de cerca de 115) e, dentro dela, só as
colunas `event_type` e `price`: 190,3 KiB. É uma redução de **cerca de 3.355
vezes** no volume e, como o Athena cobra por byte escaneado, no custo. Na
prática, as duas consultas caem no mínimo de 10 MB por consulta, mas com 1 TB
a diferença seria de cerca de US$ 5 contra menos de 1 centavo. As duas
encontraram as mesmas 4.297 compras. A receita de A sai com erro de ponto
flutuante (`...7899999989`), porque no JSON o `price` é lido como `double`;
na silver ele é `decimal(12,2)` e soma centavos exatos.

**Por que a diferença ocorre:**
1. **Poda de partição:** o filtro em `ano_mes` diz ao Athena quais pastas do S3
   ler, antes de abrir qualquer arquivo.
2. **Formato colunar:** o Parquet guarda cada coluna separada, e a consulta lê
   2 das 7 colunas.
3. **Compressão e tipos:** o Parquet comprimido ocupa 26% do JSON (medido) e
   não precisa converter texto em número.

## 4. IAM de menor privilégio

No Lab tudo roda com a `LabRole`, que é ampla e não pode ser alterada. Em
produção, eu criaria **duas roles** com confiança em `glue.amazonaws.com`.
Isto só descreve as permissões; nada foi criado no Lab.

**Role do job (`mercadofacil-etl`)**

| Permissão | Recurso | Por quê |
|---|---|---|
| `s3:GetObject` | `arn:aws:s3:::<bucket>/raw/*`, `.../scripts/job.py` | ler a raw e o script |
| `s3:ListBucket`, com condição `s3:prefix` em `raw/`, `silver/`, `quarentena/`, `gold/` | `arn:aws:s3:::<bucket>` | listar os arquivos de entrada e as pastas de saída |
| `s3:PutObject`, `s3:DeleteObject` | `.../silver/*`, `.../quarentena/*`, `.../gold/*` | gravar as camadas. O `DeleteObject` é necessário porque o modo `overwrite` e a pasta `_temporary` do Spark apagam arquivos |
| `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents` | `arn:aws:logs:us-east-1:<conta>:log-group:/aws-glue/*` | logs do job |
| `cloudwatch:PutMetricData`, com condição `cloudwatch:namespace = Glue` | `*` | métricas do job (`--enable-metrics`) |

Sem `s3:PutObject` em `raw/`, o job não pode alterar a origem, e sem acesso a
`glue:*` do catálogo ele não altera tabelas, porque grava por caminho.

**Role do crawler (`mercadofacil-gold-crawler`)**

| Permissão | Recurso |
|---|---|
| `s3:GetObject` em `.../gold/*` e `s3:ListBucket` com prefixo `gold/` | bucket |
| `glue:GetDatabase`, `glue:GetTable(s)`, `glue:CreateTable`, `glue:UpdateTable`, `glue:BatchCreatePartition`, `glue:BatchGetPartition` | `catalog`, `database/mercadofacil_gold`, `table/mercadofacil_gold/*` |
| `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents` | `log-group:/aws-glue/crawlers*` |

Quem consulta no Athena precisaria só de `athena:StartQueryExecution`,
`GetQueryExecution` e `GetQueryResults` no workgroup, de leitura do catálogo
e de `gold/`, e de escrita em `athena-resultados/`.

## 5. O que precisei contornar no Learner Lab

| Restrição | Contorno |
|---|---|
| A SCP bloqueia `aws_s3_bucket` | o bucket é um recurso `AWS::S3::Bucket` numa pilha CloudFormation (`aws_cloudformation_stack`), com criptografia, bloqueio de acesso público e `BucketOwnerEnforced` declarados na própria pilha |
| O bucket precisa ser esvaziado no `destroy`, mas a pilha não apaga bucket com objetos | `terraform_data` com um `local-exec` de destroy (`aws s3 rm --recursive`), que roda antes da remoção da pilha porque depende dela |
| Não é possível criar roles ou políticas IAM | o job e o crawler usam a `LabRole` por ARN, recebido como variável e validado por regex. O IAM mínimo fica só descrito (seção 4) |
| Região fixa | provider em `us-east-1`. A região "pt-br" não existe na AWS; a mais próxima seria `sa-east-1`, mas o Lab não permite |
| Credenciais expiram a cada sessão de cerca de 4 h | ficam só em `~/.aws/credentials`, fora do repositório, e são trocadas a cada sessão. O `terraform destroy` é feito ao fim de cada sessão |
| O enunciado fixa o Glue 4.0 | o custo usa o preço do Glue 4.0; as versões mais baratas aparecem só como sugestão (seção 2) |

**Bônus:** não implementado.
