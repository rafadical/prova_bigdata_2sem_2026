# Relatório de uso de IA

## Ferramenta e período
- **Ferramenta:** Claude Code (app desktop), modelo Claude Opus 5.5, da Anthropic.
- **Período:** 08/12/2026 e 09/12/2026, numa única conversa.
- **Registro completo:** [`docs/ia/conversa-01-claude.md`](ia/conversa-01-claude.md), com
  as trocas numeradas. Para cada troca, o registro traz o meu pedido
  literal, o que a IA fez, a minha decisão e os arquivos afetados. O
  registro começa na minha primeira mensagem de trabalho; mensagens
  anteriores eram só de configuração e ficaram de fora, como combinado na
  conversa.

## Regras que defini para a IA
1. **Nada entra no projeto sem a minha aprovação.** A IA montava cada etapa num
   rascunho fora do repositório, testava e me mandava para análise. Só
   depois do meu "aprovo" ela gravava no projeto (por exemplo, nas trocas
   6 e 7 para o `wordcount` e 33 e 34 para o job).
2. **A IA não usa o git.** Commits, push, fork e PR foram feitos por mim; a
   IA só me ensinou os comandos.
3. **Credenciais só na minha máquina.** Colei as credenciais do Learner Lab em
   `~/.aws/credentials`. A IA nunca as recebeu na conversa nem as gravou no
   repositório. O número da conta aparece mascarado nos logs e documentos, e
   o `terraform.tfvars` com o ARN real não é versionado.
4. **Tudo registrado** no log de conversa, troca a troca.

## Para que usei a IA
| Parte | O que a IA fez | O que eu fiz |
|---|---|---|
| Planejamento | propôs a estrutura do `planejamento.md` e o formato do log; gerou o desenho de arquitetura por script (PNG e fonte editável do Excalidraw) | revisei e aprovei (trocas 1, 44 e 45) |
| Parte A (11 estágios) | escreveu o código, os testes (25) e as entradas do `DECISOES.md` | analisei e aprovei estágio por estágio (trocas 6 a 27); fiz os commits |
| Modelo dimensional e visualização | propôs o esquema estrela, a consulta e os gráficos | aprovei (trocas 22 a 25) |
| Parte B | escreveu o Terraform, o job, os testes com dados sujos, os scripts da AWS e o `nuvem.md`; consultou os preços da AWS | colei as credenciais, aprovei; executo no Lab e tiro as evidências |
| Parte C | mediu a amostra e a escala e rascunhou `fundamentos.md`, `analise.md`, a revisão do `planejamento.md` e este relatório | revisei; a seção "O que aprendi" é minha |

## Como verifiquei o que a IA produziu
- **Testes no mesmo ambiente da correção:** tudo rodou no container do
  `Dockerfile`, sem rede (`--network none`). No fim, 30 testes passaram (25
  da Parte A e 5 do job).
- **Conferência independente:** cada resultado foi comparado com um cálculo
  feito por outro caminho. A receita do `sql` foi conferida contra o
  arquivo, e a gold do job contra o estágio `sql` com 100 mil eventos
  (idêntica, centavo a centavo).
- **Terraform:** `fmt -check`, `validate` e `plan` com as credenciais da
  sessão. O `plan` só lê, então nada foi criado sem eu executar o `apply`.
- **Leitura do código e dos documentos** antes de cada aprovação.

## Erros da IA e como foram pegos
| Troca | Erro | Como apareceu | Correção |
|---|---|---|---|
| 3 | o Spark não iniciava no container sem rede (`UnknownHostException`) | teste no container | variáveis `SPARK_LOCAL_IP` e `SPARK_LOCAL_HOSTNAME` no `Dockerfile`, aprovadas por mim (troca 4) |
| 33 | usou `F.nullif`, que não funciona no PySpark 3.5.1 | teste do job | troca por `F.when` |
| 33 | o job lia só 1 evento: a opção `multiLine` dos produtos vazava para a leitura dos eventos | teste com dados sujos (contagens erradas) | um leitor novo para cada arquivo |
| 34 | um script da AWS ficou com um caractere de controle no lugar de `\r` | inspeção dos bytes do arquivo | corrigido antes de gravar |
| 38 | o script de estatísticas carregou os 5 milhões de eventos de uma vez em memória e **travou o Docker Desktop**, que divide 7,4 GB com outros projetos meus | o Docker parou de responder (erro 500) | a IA reescreveu o script para ler linha a linha; com a minha autorização (troca 41), reiniciou o Docker, contornou o arquivo de *socket* corrompido renomeando a pasta e parou os outros containers, sem apagar nada |

Nenhum desses erros chegou ao projeto: todos foram pegos nos testes, antes
da minha aprovação. O do Docker não afetou o projeto, mas afetou a minha
máquina, e foi resolvido sem perda de dados.

## Onde a IA discordou de mim ou me corrigiu
- **Região "pt-br" (troca 31):** pedi para a região ser pt-br. A IA explicou
  que isso não é uma região da AWS e que o Learner Lab só permite
  `us-east-1`, e manteve essa região. Registrei o motivo no `nuvem.md`.
- **Commits fora da pasta do repositório (troca 5):** meu `git commit` falhou.
  A IA mostrou que o terminal estava na pasta de cima e me passou os
  comandos corretos; eu mesmo fiz o commit.
- **Preços da AWS:** as páginas de preços não mostravam as tabelas sem
  JavaScript. Em vez de usar valores de memória, a IA buscou os preços na
  AWS Price List API, a fonte oficial, e registrou a data de publicação de
  cada um.

## Limites e riscos do uso
- **Dependência:** a IA escreveu a maior parte do código. Para não aprovar sem
  entender, cada entrega veio com a explicação das escolhas e das
  alternativas (no `DECISOES.md`) e com os testes que provam as regras do
  enunciado.
- **A IA também apontou limites do próprio trabalho:** na análise, ela mostrou
  que o modelo do estágio `ml` perde para a linha de base em escala e que o
  estágio `stream` não escala, em vez de apresentar só os resultados
  favoráveis.
- **Estimativas:** o custo de 1 TB por base extrapola as medições locais,
  supondo que o Glue rende como o meu computador. A IA marcou isso como
  premissa, e não como fato.
- **Privacidade:** não enviei à IA dados pessoais de clientes (o dataset é
  sintético) nem as chaves da AWS. Quando pedi para conferir o arquivo de
  credenciais (troca 29), a IA mostrou só os nomes dos campos e o tamanho
  de cada valor, e encontrou o token expirado sem exibir nenhum segredo. A
  identidade da sessão foi consultada só para montar o ARN da LabRole, com
  o número da conta mascarado.

## O que aprendi
<!-- seção pessoal: escreva com as suas palavras -->
Com esse trabalho, aprendi como funciona na prática uma plataforma de Big Data, desde a coleta até a análise dos dados. Entendi a importância de organizar os dados em camadas, separando os dados brutos, limpos e prontos para análise. Também aprendi a utilizar ferramentas como Docker, Spark, Python e SQL para processar grandes volumes de informações. Conheci um pouco mais sobre a AWS e como utilizar serviços na nuvem para armazenar e consultar dados. Aprendi que nem todos os dados estão corretos e que é importante validar e separar informações com erros. Também percebi que nem sempre um modelo de inteligência artificial apresenta bons resultados, sendo necessário testar e analisar com cuidado. No geral, aprendi que construir uma plataforma de dados exige planejamento, organização, testes e bastante atenção aos detalhes.
