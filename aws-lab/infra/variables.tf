variable "aws_region" {
  description = "Regiao AWS obrigatoria do AWS Academy Learner Lab."
  type        = string
  default     = "us-east-1"

  validation {
    condition     = var.aws_region == "us-east-1"
    error_message = "A entrega no AWS Academy Learner Lab deve usar a regiao us-east-1."
  }
}

variable "lab_role_arn" {
  description = "ARN da LabRole pre-existente no AWS Academy Learner Lab (proibido criar IAM)."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/.+", var.lab_role_arn))
    error_message = "Informe um ARN valido de role IAM (ex.: arn:aws:iam::123456789012:role/LabRole)."
  }
}

variable "bucket_name" {
  description = "Nome globalmente unico do bucket S3 privado do Data Lake (ex.: mercadofacil-datalake-<ra>)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "O nome do bucket deve conter apenas letras minusculas, numeros e hifens (3 a 63 caracteres)."
  }
}

variable "project_prefix" {
  description = "Prefixo padrao para nomeacao dos recursos do projeto."
  type        = string
  default     = "mercadofacil"
}

variable "database_name" {
  description = "Nome do banco no AWS Glue Data Catalog para a camada gold."
  type        = string
  default     = "mercadofacil_gold"
}

variable "glue_worker_type" {
  description = "Tipo de worker do AWS Glue Job 4.0 (G.1X = 1 DPU / 4 vCPU / 16 GB RAM)."
  type        = string
  default     = "G.1X"

  validation {
    condition     = contains(["G.1X", "G.2X", "G.025X"], var.glue_worker_type)
    error_message = "Use um tipo de worker suportado pelo Glue 4.0 (G.025X, G.1X ou G.2X)."
  }
}

variable "glue_number_of_workers" {
  description = "Quantidade de workers do AWS Glue Job 4.0 (minimo 2)."
  type        = number
  default     = 2

  validation {
    condition     = var.glue_number_of_workers >= 2 && var.glue_number_of_workers <= 10
    error_message = "Informe entre 2 e 10 workers para controlar o consumo no Learner Lab."
  }
}
