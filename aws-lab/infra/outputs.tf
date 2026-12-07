output "bucket_name" {
  description = "Nome do bucket S3 privado provisionado via CloudFormation."
  value       = local.bucket_name
}

output "s3_raw_uri" {
  description = "URI S3 de destino para ingestao dos dados brutos (camada raw)."
  value       = "s3://${local.bucket_name}/raw/"
}

output "glue_database_name" {
  description = "Nome do banco criado no AWS Glue Data Catalog."
  value       = aws_glue_catalog_database.gold.name
}

output "glue_job_name" {
  description = "Nome do AWS Glue Job 4.0 responsavel pelo ETL raw -> silver/quarentena -> gold."
  value       = aws_glue_job.etl_mercadofacil.name
}

output "glue_crawler_name" {
  description = "Nome do AWS Glue Crawler configurado para catalogar a camada gold."
  value       = aws_glue_crawler.gold.name
}

output "athena_output_uri" {
  description = "URI S3 para gravacao dos resultados das consultas do Amazon Athena."
  value       = "s3://${local.bucket_name}/athena-results/"
}
