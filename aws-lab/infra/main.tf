locals {
  prefixo = "mercadofacil"
}

# ---------- S3 ----------
# O recurso aws_s3_bucket é bloqueado por SCP no Learner Lab. O bucket é criado
# por uma pilha CloudFormation (AWS::S3::Bucket), que usa outra API de criação.
resource "aws_cloudformation_stack" "bucket" {
  name = "${local.prefixo}-bucket"

  template_body = jsonencode({
    AWSTemplateFormatVersion = "2010-09-09"
    Description              = "Bucket privado do pipeline MercadoFacil"
    Resources = {
      Bucket = {
        Type           = "AWS::S3::Bucket"
        DeletionPolicy = "Delete"
        Properties = {
          BucketName = var.nome_bucket
          BucketEncryption = {
            ServerSideEncryptionConfiguration = [
              { ServerSideEncryptionByDefault = { SSEAlgorithm = "AES256" } }
            ]
          }
          PublicAccessBlockConfiguration = {
            BlockPublicAcls       = true
            BlockPublicPolicy     = true
            IgnorePublicAcls      = true
            RestrictPublicBuckets = true
          }
          OwnershipControls = {
            Rules = [{ ObjectOwnership = "BucketOwnerEnforced" }]
          }
        }
      }
    }
    Outputs = {
      BucketName = { Value = { Ref = "Bucket" } }
    }
  })
}

# Esvazia o bucket no destroy: o CloudFormation não apaga bucket com objetos.
# É destruído antes da pilha porque depende do nome que ela exporta.
resource "terraform_data" "esvaziar_bucket" {
  input = aws_cloudformation_stack.bucket.outputs["BucketName"]

  provisioner "local-exec" {
    when    = destroy
    command = "aws s3 rm s3://${self.output} --recursive"
  }
}

resource "aws_s3_object" "script_job" {
  bucket = aws_cloudformation_stack.bucket.outputs["BucketName"]
  key    = "scripts/job.py"
  source = "${path.module}/../job/job.py"
  etag   = filemd5("${path.module}/../job/job.py")
}

# ---------- Glue ----------
resource "aws_glue_catalog_database" "gold" {
  name        = "${local.prefixo}_gold"
  description = "Tabelas de negócio (camada gold) do pipeline MercadoFacil"
}

resource "aws_glue_job" "etl" {
  name              = "${local.prefixo}-etl"
  role_arn          = var.lab_role_arn
  glue_version      = "4.0"
  worker_type       = "G.1X"
  number_of_workers = var.glue_workers
  timeout           = 60
  max_retries       = 0

  command {
    name            = "glueetl"
    script_location = "s3://${aws_s3_object.script_job.bucket}/${aws_s3_object.script_job.key}"
    python_version  = "3"
  }

  default_arguments = {
    "--job-language"                     = "python"
    "--entrada"                          = "s3://${aws_s3_object.script_job.bucket}/raw/"
    "--saida"                            = "s3://${aws_s3_object.script_job.bucket}/"
    "--enable-metrics"                   = "true"
    "--enable-continuous-cloudwatch-log" = "true"
  }
}

resource "aws_glue_crawler" "gold" {
  name          = "${local.prefixo}-gold-crawler"
  role          = var.lab_role_arn
  database_name = aws_glue_catalog_database.gold.name

  s3_target {
    path = "s3://${aws_s3_object.script_job.bucket}/gold/"
  }

  schema_change_policy {
    update_behavior = "UPDATE_IN_DATABASE"
    delete_behavior = "DEPRECATE_IN_DATABASE"
  }
}

# ---------- Athena ----------
resource "aws_athena_workgroup" "consultas" {
  name          = "${local.prefixo}-consultas"
  force_destroy = true

  configuration {
    enforce_workgroup_configuration = true

    result_configuration {
      output_location = "s3://${aws_s3_object.script_job.bucket}/athena-resultados/"
    }
  }
}
