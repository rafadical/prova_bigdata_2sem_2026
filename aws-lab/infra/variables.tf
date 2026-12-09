variable "regiao" {
  description = "Região AWS. O Learner Lab só permite us-east-1."
  type        = string
  default     = "us-east-1"
}

variable "lab_role_arn" {
  description = "ARN da LabRole do Learner Lab (arn:aws:iam::<conta>:role/LabRole)."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/LabRole$", var.lab_role_arn))
    error_message = "Informe o ARN completo da LabRole: arn:aws:iam::<conta>:role/LabRole."
  }
}

variable "nome_bucket" {
  description = "Nome do bucket S3 (único no mundo; minúsculas, números e hífens)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.nome_bucket))
    error_message = "Nome de bucket inválido: use 3 a 63 caracteres, minúsculas, números e hífens."
  }
}

variable "glue_workers" {
  description = "Número de workers G.1X do Glue Job (mínimo 2)."
  type        = number
  default     = 2
}
