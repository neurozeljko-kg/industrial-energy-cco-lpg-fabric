variable "aws_region" {
  description = "AWS region for the Industrial KG Fabric infrastructure."
  type        = string
  default     = "eu-central-1"
}

variable "project_name" {
  description = "Short project identifier used as resource name prefix."
  type        = string
  default     = "industrial-kg"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)."
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod."
  }
}

variable "vpc_cidr" {
  description = "CIDR block for the private Knowledge Fabric VPC."
  type        = string
  default     = "10.42.0.0/16"
}

variable "availability_zones" {
  description = "Two availability zones for private Neptune subnets."
  type        = list(string)
  default     = ["eu-central-1a", "eu-central-1b"]
}

variable "neptune_instance_class" {
  description = "Amazon Neptune instance class for Gremlin graph workloads."
  type        = string
  default     = "db.t3.medium"
}

variable "enable_neptune_cluster" {
  description = "Set true to provision the Amazon Neptune cluster (Gremlin target)."
  type        = bool
  default     = true
}