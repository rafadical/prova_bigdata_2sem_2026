# Evidências da execução no Learner Lab

Um print por item, com **data e hora visíveis** e com o número da conta, o
`UserId`, as chaves, os tokens e o nome da sessão **mascarados**. O console
deve mostrar a região `us-east-1`.

| Arquivo | O que mostrar | Comando (seção 1 do `aws-lab/nuvem.md`) |
|---|---|---|
| `1-identidade.png` | sessão `voclabs` ou `LabRole` | `date; aws sts get-caller-identity` |
| `2-apply.png` | `Apply complete!` e os outputs | `date; terraform -chdir=aws-lab/infra apply` |
| `3-raw-s3.png` | `Total Objects` e `Total Size` da raw em escala | `bash aws-lab/scripts/enviar_raw.sh` |
| `4-glue-succeeded.png` | o job em `SUCCEEDED` (terminal ou console do Glue) | `bash aws-lab/scripts/rodar_job.sh` |
| `5-athena.png` | a consulta na gold com o resultado | `bash aws-lab/scripts/athena.sh aws-lab/scripts/sql/gold.sql` ou o console do Athena |
| `6-destroy.png` | `Destroy complete!` | `date; terraform -chdir=aws-lab/infra destroy` |
