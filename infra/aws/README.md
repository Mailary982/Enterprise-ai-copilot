# AWS Deployment Guide (`infra/aws`)

This directory provides Terraform Infrastructure-as-Code for deploying the Enterprise AI Knowledge & Operations Copilot on AWS using a container-first architecture:

- **Networking**: VPC with 2 public subnets (ALB) and 2 private subnets (ECS Fargate, RDS PostgreSQL 16 + `pgvector`, ElastiCache Redis).
- **Compute**: ECS Fargate service behind an Application Load Balancer (`/health/live` health check).
- **Data & Storage**:
  - Amazon RDS PostgreSQL 16 (`storage_encrypted = true`, private subnets only)
  - Amazon ElastiCache Redis 7
  - Amazon S3 (`AES256` encryption, public access blocked)
- **Secrets & Observability**: AWS Secrets Manager (`GEMINI_API_KEY`, `JWT_SECRET_KEY`) and CloudWatch Logs (`/ecs/<env>/api`).

## Deployment Sequence

1. Build and push the backend image to the provisioned ECR repository:
   ```bash
   docker build -t <ecr-url>:<tag> .
   docker push <ecr-url>:<tag>
   ```
2. Populate secrets in AWS Secrets Manager (`gemini_api_key`, `jwt_secret`) and set `DATABASE_URL`.
3. Provision infrastructure:
   ```bash
   cd infra/aws
   terraform init
   terraform apply -var="db_password=..." -var="container_image=<ecr-url>:<tag>"
   ```
4. Database migrations run automatically on container startup via `scripts/start.sh` (`alembic upgrade head`).
5. Verify `/health/live` and `/health/ready` via the ALB DNS name (attach an ACM certificate for HTTPS termination in production).
