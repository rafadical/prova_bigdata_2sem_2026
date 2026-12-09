output "bucket" {
  description = "Nome do bucket do pipeline."
  value       = aws_cloudformation_stack.bucket.outputs["BucketName"]
}

output "glue_job" {
  description = "Nome do Glue Job de ETL."
  value       = aws_glue_job.etl.name
}

output "crawler" {
  description = "Nome do crawler da camada gold."
  value       = aws_glue_crawler.gold.name
}

output "database" {
  description = "Banco do Data Catalog com as tabelas gold."
  value       = aws_glue_catalog_database.gold.name
}

output "athena_workgroup" {
  description = "Workgroup do Athena com resultados gravados no bucket."
  value       = aws_athena_workgroup.consultas.name
}
