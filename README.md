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

## Next steps

# 4-Week Plan — Real-Time Order Platform

A study project with two ingestion paths, inspired by the architecture DoorDash has published:

- **Path A — app events:** event generator (Python, Avro) → Kafka + Schema Registry → Flink SQL → Iceberg on S3 → Trino
- **Path B — CDC:** Postgres → Debezium → Kafka → Spark Structured Streaming → Iceberg on S3 → Trino
- **Shared layers:** dbt (Trino and Snowflake) → data quality tests and freshness SLO → Airflow → text-to-SQL agent with evals

**Environment:** AWS (Free plan), two m7i-flex.large EC2 instances — `ingest` (Postgres, Kafka, Schema Registry, Debezium) and `process` (Flink, Spark, Trino or Airflow, one at a time) — with S3 as the lakehouse.

---

## Week 1 — Nov 30 to Dec 4 · Foundation, Kafka and CDC

- [ ] **Mon** — AWS account (Free plan), MFA, IAM user, AWS Budgets alert; `ingest` EC2 instance with Docker; Cursor connected via Remote-SSH; repository; ADR-001 (scope, stack and cost)
- [ ] **Tue** — OLTP order model in Postgres; Python data generator with pytest
- [ ] **Wed** — Kafka (KRaft) + Schema Registry; app event producer with Avro schema; schema compatibility test
- [ ] **Thu** — Debezium: Postgres CDC → Kafka
- [ ] **Fri** — Idempotent consumer; replay test with no duplicates; ADR on delivery semantics (at-least-once vs. exactly-once)

## Week 2 — Dec 7 to Dec 11 · Stream processing and lakehouse

- [ ] **Mon** — `process` EC2 instance; security group allowing access to Kafka; S3 bucket + IAM permissions; Flink SQL reading events with windows
- [ ] **Tue** — Flink → Iceberg on S3 (Path A complete)
- [ ] **Wed** — Spark Structured Streaming: CDC from Kafka → Iceberg with upserts (Path B complete)
- [ ] **Thu** — Trino querying Iceberg; 3 queries with window functions; reading the EXPLAIN plan
- [ ] **Fri** — Break it on purpose (incompatible schema change) and debug; ADR Flink vs. Spark Streaming

## Week 3 — Dec 14 to Dec 18 · Modeling, orchestration, IaC and CI

- [ ] **Mon** — Terraform: S3 bucket, IAM, security groups and budget as code
- [ ] **Tue** — dbt on Trino (dbt-trino): staging, marts, tests, incremental model
- [ ] **Wed** — Airflow orchestrating a Spark batch job + dbt
- [ ] **Thu** — Freshness SLO with alerting; debug an Airflow failure
- [ ] **Fri** — GitHub Actions: pytest, schema validation on PRs, dbt compile; production cost estimate

## Week 4 — Dec 21 to Dec 24 · Snowflake, AI and wrap-up

- [ ] **Mon** — Snowflake trial (AWS us-east-1); external stage on S3 → COPY INTO; dbt with Snowflake target (same models)
- [ ] **Tue** — Text-to-SQL agent (Gemini or Bedrock) over the marts; 20 evaluation questions; measure accuracy
- [ ] **Wed** — README and architecture diagram; critical review of an AI-generated PR; `terraform destroy` and terminate EC2 instances
- [ ] **Thu** — Final review: ADR documentation and lessons learned
- [ ] **Fri (Dec 25)** — Holiday — buffer

---

## Architecture decisions (planned ADRs)

- [ ] ADR-001 — Scope, stack and cost
- [ ] Two small instances vs. one large instance
- [ ] Delivery semantics (at-least-once vs. exactly-once)
- [ ] Flink vs. Spark Structured Streaming
- [ ] Kafka on EC2 vs. Amazon MSK
- [ ] Iceberg on S3 vs. loading directly into the warehouse

## Cost rules

- Stop the EC2 instances at the end of each day (Stop, not Terminate)
- Start `process` only when needed, one service at a time
- Single region: us-east-1
- Snowflake: X-Small warehouse with 60-second auto-suspend
- End of project: `terraform destroy`, terminate the EC2 instances, delete the bucket