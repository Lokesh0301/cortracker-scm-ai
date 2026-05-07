################################################################################
# CorTracker SCM-AI — AWS Infrastructure
# Terraform >= 1.8 | AWS Provider ~> 5.0
################################################################################

terraform {
  required_version = ">= 1.8.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    bucket         = "cortracker-terraform-state"
    key            = "scm-ai/terraform.tfstate"
    region         = "us-east-1"
    encrypt        = true
    dynamodb_table = "cortracker-terraform-locks"
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "scm-ai"
      Environment = var.environment
      ManagedBy   = "terraform"
      Owner       = "cortracker-engineering"
    }
  }
}

################################################################################
# Data Sources
################################################################################

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

################################################################################
# ECR Repository
################################################################################

resource "aws_ecr_repository" "scm_ai" {
  name                 = "cortracker-scm-ai"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }
}

resource "aws_ecr_lifecycle_policy" "scm_ai" {
  repository = aws_ecr_repository.scm_ai.name

  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Keep last 20 production images"
        selection = {
          tagStatus     = "tagged"
          tagPrefixList = ["main"]
          countType     = "imageCountMoreThan"
          countNumber   = 20
        }
        action = { type = "expire" }
      },
      {
        rulePriority = 2
        description  = "Remove untagged images after 7 days"
        selection = {
          tagStatus   = "untagged"
          countType   = "sinceImagePushed"
          countUnit   = "days"
          countNumber = 7
        }
        action = { type = "expire" }
      }
    ]
  })
}

################################################################################
# ECS Cluster
################################################################################

resource "aws_ecs_cluster" "main" {
  name = "cortracker-${var.environment}"

  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_ecs_cluster_capacity_providers" "main" {
  cluster_name       = aws_ecs_cluster.main.name
  capacity_providers = ["FARGATE", "FARGATE_SPOT"]

  default_capacity_provider_strategy {
    capacity_provider = "FARGATE"
    weight            = 1
    base              = 1
  }
}

################################################################################
# ECS Task Definition
################################################################################

resource "aws_ecs_task_definition" "scm_ai_api" {
  family                   = "scm-ai-api-${var.environment}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.task_cpu
  memory                   = var.task_memory
  execution_role_arn       = aws_iam_role.ecs_execution.arn
  task_role_arn            = aws_iam_role.ecs_task.arn

  container_definitions = jsonencode([
    {
      name  = "scm-ai-api"
      image = "${aws_ecr_repository.scm_ai.repository_url}:latest"

      portMappings = [
        { containerPort = 8000, protocol = "tcp" }
      ]

      environment = [
        { name = "APP_ENV",    value = var.environment },
        { name = "AWS_REGION", value = var.aws_region },
      ]

      secrets = [
        { name = "OPENAI_API_KEY",  valueFrom = aws_ssm_parameter.openai_api_key.arn },
        { name = "DATABASE_URL",    valueFrom = aws_ssm_parameter.database_url.arn },
        { name = "REDIS_URL",       valueFrom = aws_ssm_parameter.redis_url.arn },
        { name = "SECRET_KEY",      valueFrom = aws_ssm_parameter.secret_key.arn },
      ]

      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.scm_ai.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "api"
        }
      }

      healthCheck = {
        command     = ["CMD-SHELL", "curl -f http://localhost:8000/health || exit 1"]
        interval    = 30
        timeout     = 10
        retries     = 3
        startPeriod = 40
      }

      essential = true
    }
  ])
}

################################################################################
# ECS Service
################################################################################

resource "aws_ecs_service" "scm_ai_api" {
  name            = "scm-ai-api"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.scm_ai_api.arn
  desired_count   = var.desired_count

  capacity_provider_strategy {
    capacity_provider = "FARGATE"
    weight            = 1
    base              = 1
  }

  network_configuration {
    subnets          = var.private_subnet_ids
    security_groups  = [aws_security_group.ecs_tasks.id]
    assign_public_ip = false
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.scm_ai.arn
    container_name   = "scm-ai-api"
    container_port   = 8000
  }

  deployment_configuration {
    minimum_healthy_percent = 100
    maximum_percent         = 200

    deployment_circuit_breaker {
      enable   = true
      rollback = true
    }
  }

  lifecycle {
    ignore_changes = [task_definition, desired_count]
  }

  depends_on = [aws_lb_listener.https]
}

################################################################################
# CloudWatch Logs
################################################################################

resource "aws_cloudwatch_log_group" "scm_ai" {
  name              = "/ecs/cortracker/scm-ai/${var.environment}"
  retention_in_days = var.environment == "production" ? 90 : 14
}

################################################################################
# SSM Parameters (secrets)
################################################################################

resource "aws_ssm_parameter" "openai_api_key" {
  name  = "/cortracker/scm-ai/${var.environment}/OPENAI_API_KEY"
  type  = "SecureString"
  value = "PLACEHOLDER"   # Set via AWS Console or CI/CD — never in Terraform state

  lifecycle { ignore_changes = [value] }
}

resource "aws_ssm_parameter" "database_url" {
  name  = "/cortracker/scm-ai/${var.environment}/DATABASE_URL"
  type  = "SecureString"
  value = "PLACEHOLDER"
  lifecycle { ignore_changes = [value] }
}

resource "aws_ssm_parameter" "redis_url" {
  name  = "/cortracker/scm-ai/${var.environment}/REDIS_URL"
  type  = "SecureString"
  value = "PLACEHOLDER"
  lifecycle { ignore_changes = [value] }
}

resource "aws_ssm_parameter" "secret_key" {
  name  = "/cortracker/scm-ai/${var.environment}/SECRET_KEY"
  type  = "SecureString"
  value = "PLACEHOLDER"
  lifecycle { ignore_changes = [value] }
}
