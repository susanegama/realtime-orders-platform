# Realtime Orders Platform

A study project that rebuilds a real-time food-delivery data platform,
inspired by DoorDash's public architecture, at zero cost on the AWS free plan.

## Ingestion paths
- **Path A — App events (Iguazu-style):** event generator (Python, Avro)
  → Kafka + Schema Registry → Flink SQL → Iceberg on S3 → Trino
- **Path B — Database CDC:** Postgres (orders) → Debezium → Kafka
  → Spark Structured Streaming (upserts) → Iceberg on S3 → Trino

## Shared layers
dbt (Trino, then Snowflake) · data quality tests and freshness SLOs ·
Airflow orchestration · text-to-SQL agent with evals

## Stack
Kafka · Flink · Spark · Iceberg · Trino · Snowflake · Airflow · dbt ·
Postgres · Debezium · Terraform · AWS (EC2, S3, IAM) · GitHub Actions

## Status
Work in progress — see `docs/adr/` for architecture decisions.
