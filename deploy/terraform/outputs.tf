output "artifacts_bucket_name" {
  description = "Encrypted S3 bucket storing Delta Lake, Parquet, RDF-star, and export artifacts."
  value       = aws_s3_bucket.artifacts.bucket
}

output "neptune_endpoint" {
  description = "Writer endpoint for Amazon Neptune Gremlin/SPARQL."
  value       = var.enable_neptune_cluster ? aws_neptune_cluster.fabric[0].endpoint : ""
}

output "neptune_reader_endpoint" {
  description = "Reader endpoint for read-only Gremlin analytics."
  value       = var.enable_neptune_cluster ? aws_neptune_cluster.fabric[0].reader_endpoint : ""
}
