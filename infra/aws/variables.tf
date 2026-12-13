variable "project_name" {
  type        = string
  default     = "enterprise-ai-copilot"
  description = "Resource name prefix."
}

variable "environment" {
  type        = string
  default     = "staging"
  description = "Deployment environment (staging or production)."
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "db_username" {
  type      = string
  default   = "copilot"
  sensitive = true
}

variable "db_password" {
  type      = string
  sensitive = true
}

variable "container_image" {
  type        = string
  description = "ECR image URI for the FastAPI backend."
}

variable "acm_certificate_arn" {
  type        = string
  default     = ""
  description = "Optional ACM certificate ARN for HTTPS ALB listener."
}
