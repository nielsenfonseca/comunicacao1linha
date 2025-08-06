output "knowledge_bucket" {
  value = aws_s3_bucket.knowledge.bucket
}

output "output_bucket" {
  value = aws_s3_bucket.output.bucket
}

output "sqs_url" {
  value = aws_sqs_queue.events.url
}

output "kendra_index_id" {
  value = aws_kendra_index.coaf_index.id
}

output "kendra_region" {
  value = "us-east-1"
}

# Novas saídas:
output "clientes_table_name" {
  description = "Nome da tabela DynamoDB de clientes"
  value       = aws_dynamodb_table.clientes.name
}

output "transacoes_table_name" {
  description = "Nome da tabela DynamoDB de transações"
  value       = aws_dynamodb_table.transacoes.name
}