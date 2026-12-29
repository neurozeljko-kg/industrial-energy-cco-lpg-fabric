terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

locals {
  name_prefix = "${var.project_name}-${var.environment}"
  common_tags = {
    Project     = "industrial-energy-cco-lpg-fabric"
    Environment = var.environment
    ManagedBy   = "terraform"
    Ontology    = "BFO2020-CCO-IOF-SHACL"
  }
}

resource "aws_vpc" "fabric" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true
  tags                 = merge(local.common_tags, { Name = "${local.name_prefix}-vpc" })
}

resource "aws_subnet" "private" {
  count             = length(var.availability_zones)
  vpc_id            = aws_vpc.fabric.id
  cidr_block        = cidrsubnet(var.vpc_cidr, 8, count.index + 1)
  availability_zone = var.availability_zones[count.index]
  tags              = merge(local.common_tags, { Name = "${local.name_prefix}-private-${count.index}" })
}

resource "aws_security_group" "neptune" {
  name        = "${local.name_prefix}-neptune-sg"
  description = "Allow Gremlin/SPARQL traffic (8182) strictly within the Fabric VPC."
  vpc_id      = aws_vpc.fabric.id

  ingress {
    description = "Neptune Gremlin/SPARQL HTTPS inside VPC"
    from_port   = 8182
    to_port     = 8182
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = [var.vpc_cidr]
  }

  tags = local.common_tags
}

# Encrypted S3 bucket for Delta Lake tables, Parquet snapshots, RDF-star & sanitized exports
resource "aws_s3_bucket" "artifacts" {
  bucket_prefix = "${local.name_prefix}-data-"
  force_destroy = var.environment != "prod"
  tags          = local.common_tags
}

resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket                  = aws_s3_bucket.artifacts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Amazon Neptune (target for queries/gremlin/g01..g10.groovy)
resource "aws_neptune_subnet_group" "fabric" {
  count      = var.enable_neptune_cluster ? 1 : 0
  name       = "${local.name_prefix}-neptune-subnets"
  subnet_ids = aws_subnet.private[*].id
  tags       = local.common_tags
}

resource "aws_neptune_cluster" "fabric" {
  count                               = var.enable_neptune_cluster ? 1 : 0
  cluster_identifier                  = "${local.name_prefix}-neptune"
  engine                              = "neptune"
  backup_retention_period             = 7
  preferred_backup_window             = "02:00-03:00"
  iam_database_authentication_enabled = true
  storage_encrypted                   = true
  skip_final_snapshot                 = var.environment != "prod"
  neptune_subnet_group_name           = aws_neptune_subnet_group.fabric[0].name
  vpc_security_group_ids              = [aws_security_group.neptune.id]
  tags                                = local.common_tags
}

resource "aws_neptune_cluster_instance" "primary" {
  count              = var.enable_neptune_cluster ? 1 : 0
  identifier         = "${local.name_prefix}-neptune-01"
  cluster_identifier = aws_neptune_cluster.fabric[0].id
  engine             = "neptune"
  instance_class     = var.neptune_instance_class
  tags               = local.common_tags
}
