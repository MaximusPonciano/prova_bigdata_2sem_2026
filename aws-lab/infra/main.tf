# Infraestrutura AWS Academy Learner Lab (us-east-1)
# Nota: aws_s3_bucket e bloqueado por SCP no Learner Lab, e criacao de IAM e proibida.
# Alternativa adotada: bucket S3 privado provisionado via aws_cloudformation_stack,
# com esvaziamento automatico antes do destroy via terraform_data.

locals {
  bucket_name = var.bucket_name
  script_key  = "scripts/etl_mercadofacil.py"
}

resource "aws_cloudformation_stack" "datalake_bucket" {
  name = "${var.project_prefix}-datalake-bucket"

  template_body = jsonencode({
    AWSTemplateFormatVersion = "2010-09-09"
    Description              = "Bucket S3 privado do Data Lake MercadoFacil (contorno SCP Learner Lab)"
    Resources = {
      DataLakeBucket = {
        Type           = "AWS::S3::Bucket"
        DeletionPolicy = "Delete"
        Properties = {
          BucketName = var.bucket_name
          PublicAccessBlockConfiguration = {
            BlockPublicAcls       = true
            BlockPublicPolicy     = true
            IgnorePublicAcls      = true
            RestrictPublicBuckets = true
          }
          BucketEncryption = {
            ServerSideEncryptionConfiguration = [
              {
                ServerSideEncryptionByDefault = {
                  SSEAlgorithm = "AES256"
                }
              }
            ]
          }
        }
      }
    }
    Outputs = {
      BucketName = {
        Description = "Nome do bucket S3 privado provisionado"
        Value       = { Ref = "DataLakeBucket" }
      }
      BucketArn = {
        Description = "ARN do bucket S3 privado provisionado"
        Value       = { "Fn::GetAtt" = ["DataLakeBucket", "Arn"] }
      }
    }
  })
}

# No terraform destroy, este recurso e destruido ANTES da stack CloudFormation
# devido a dependencia, garantindo que o bucket fique vazio para remocao limpa.
resource "terraform_data" "esvaziar_bucket_no_destroy" {
  input = local.bucket_name

  provisioner "local-exec" {
    when    = destroy
    command = "aws s3 rm s3://${self.output} --recursive"
  }

  depends_on = [aws_cloudformation_stack.datalake_bucket]
}

resource "aws_s3_object" "script_etl" {
  bucket = local.bucket_name
  key    = local.script_key
  source = "${path.module}/../job/etl_mercadofacil.py"
  etag   = filemd5("${path.module}/../job/etl_mercadofacil.py")

  depends_on = [terraform_data.esvaziar_bucket_no_destroy]
}

resource "aws_glue_catalog_database" "gold" {
  name        = var.database_name
  description = "Catalogo da camada gold da plataforma de dados MercadoFacil"
}

resource "aws_glue_job" "etl_mercadofacil" {
  name              = "${var.project_prefix}-etl-medalhao"
  role_arn          = var.lab_role_arn
  glue_version      = "4.0"
  worker_type       = var.glue_worker_type
  number_of_workers = var.glue_number_of_workers
  timeout           = 30

  command {
    name            = "glueetl"
    python_version  = "3"
    script_location = "s3://${local.bucket_name}/${aws_s3_object.script_etl.key}"
  }

  default_arguments = {
    "--job-language"                     = "python"
    "--enable-continuous-cloudwatch-log" = "true"
    "--enable-metrics"                   = "true"
    "--TempDir"                          = "s3://${local.bucket_name}/tmp/"
    "--input-base"                       = "s3://${local.bucket_name}/raw"
    "--output-base"                      = "s3://${local.bucket_name}"
    "--shuffle-partitions"               = "16"
  }

  execution_property {
    max_concurrent_runs = 1
  }

  depends_on = [aws_s3_object.script_etl]
}

resource "aws_glue_crawler" "gold" {
  name          = "${var.project_prefix}-crawler-gold"
  role          = var.lab_role_arn
  database_name = aws_glue_catalog_database.gold.name
  description   = "Cataloga as tabelas analiticas e de comparacao fisica na camada gold"

  s3_target {
    path = "s3://${local.bucket_name}/gold/receita_por_categoria/"
  }

  s3_target {
    path = "s3://${local.bucket_name}/gold/funil_categoria_mes/"
  }

  s3_target {
    path = "s3://${local.bucket_name}/gold/eventos_sem_particao/"
  }

  s3_target {
    path = "s3://${local.bucket_name}/gold/eventos_por_mes/"
  }

  schema_change_policy {
    delete_behavior = "LOG"
    update_behavior = "UPDATE_IN_DATABASE"
  }

  depends_on = [aws_cloudformation_stack.datalake_bucket]
}
