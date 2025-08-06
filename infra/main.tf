terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.7"
    }
  }
}

provider "aws" {
  region = "sa-east-1"
}

provider "aws" {
  alias  = "useast1"
  region = "us-east-1"
}

resource "random_id" "suffix" {
  byte_length = 4
}

# S3
resource "aws_s3_bucket" "knowledge" {
  bucket = "coaf-knowledge-${random_id.suffix.hex}"
}

resource "aws_s3_bucket" "output" {
  bucket = "coaf-output-${random_id.suffix.hex}"
}

# SQS
resource "aws_sqs_queue" "events" {
  name                       = "coaf-events-queue"
  visibility_timeout_seconds = 60
}

# DynamoDB tables with randomized names
resource "aws_dynamodb_table" "clientes" {
  name         = "clientes-${random_id.suffix.hex}"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "cliente_id"

  attribute {
    name = "cliente_id"
    type = "S"
  }
}

resource "aws_dynamodb_table" "transacoes" {
  name         = "transacoes-${random_id.suffix.hex}"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "transacao_id"

  attribute {
    name = "transacao_id"
    type = "S"
  }
}

# Amazon Kendra index (us-east-1)
data "aws_iam_policy_document" "kendra_assume" {
  provider = aws.useast1

  statement {
    effect = "Allow"

    principals {
      type        = "Service"
      identifiers = ["kendra.amazonaws.com"]
    }

    actions = ["sts:AssumeRole"]
  }
}

resource "aws_iam_role" "kendra_role" {
  provider           = aws.useast1
  name               = "coaf-kendra-role"
  assume_role_policy = data.aws_iam_policy_document.kendra_assume.json
}

resource "aws_iam_policy" "kendra_policy" {
  provider = aws.useast1
  name     = "coaf-kendra-policy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["kendra:BatchPutDocument", "kendra:Query"]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "kendra_attach" {
  provider   = aws.useast1
  role       = aws_iam_role.kendra_role.name
  policy_arn = aws_iam_policy.kendra_policy.arn
}

resource "aws_kendra_index" "coaf_index" {
  provider = aws.useast1
  name     = "coaf-kendra-index"
  role_arn = aws_iam_role.kendra_role.arn
  edition  = "DEVELOPER_EDITION"
}

# IAM para Lambda (sa-east-1)
data "aws_iam_policy_document" "lambda_assume" {
  statement {
    effect = "Allow"

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }

    actions = ["sts:AssumeRole"]
  }
}

resource "aws_iam_role" "lambda_role" {
  name               = "coaf-lambda-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_policy" "lambda_policy" {
  name = "coaf-lambda-policy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]
        Resource = aws_sqs_queue.events.arn
      },
      {
        Effect = "Allow"
        Action = ["dynamodb:GetItem"]
        Resource = [
          aws_dynamodb_table.clientes.arn,
          aws_dynamodb_table.transacoes.arn
        ]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = "${aws_s3_bucket.output.arn}/comunicacoes/*"
      },
      {
        Effect   = "Allow"
        Action   = ["bedrock:InvokeModel"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["kendra:Query"]
        Resource = aws_kendra_index.coaf_index.arn
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "lambda_attach" {
  role       = aws_iam_role.lambda_role.name
  policy_arn = aws_iam_policy.lambda_policy.arn
}

# Lambda e trigger SQS
resource "aws_lambda_function" "processor" {
  function_name = "coaf-processor"
  filename      = "${path.module}/../lambda-kendra.zip"
  handler       = "pipeline_kendra.lambda_handler"
  runtime       = "python3.9"
  role          = aws_iam_role.lambda_role.arn

  environment {
    variables = {
      CLIENTES_TABLE   = aws_dynamodb_table.clientes.name
      TRANSACOES_TABLE = aws_dynamodb_table.transacoes.name
      OUTPUT_BUCKET    = aws_s3_bucket.output.bucket
      KENDRA_INDEX_ID  = aws_kendra_index.coaf_index.id
      KENDRA_REGION    = "us-east-1"
    }
  }
}

resource "aws_lambda_event_source_mapping" "sqs_mapping" {
  event_source_arn = aws_sqs_queue.events.arn
  function_name    = aws_lambda_function.processor.arn
  batch_size       = 1
}
