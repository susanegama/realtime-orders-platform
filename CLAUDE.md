# CLAUDE.md — realtime-orders-platform

## Who you are working with
Susane is an Engineering Manager rebuilding hands-on skills (study plan, Day 3 onward).
She is learning: explain each step in **Brazilian Portuguese**, from scratch, before doing it.
Code, commits, PR titles, ADRs and README stay in **English** (public repo, used in interviews).
She reviews every change you make. Help her review: point out trade-offs, risks and what you removed.

## Project
Real-time orders platform modeled on DoorDash's data stack, built on AWS free tier (cost ~zero).
- Path A (app events, Iguazu pattern): Python event generator (Avro) → Kafka + Schema Registry → Flink SQL → Iceberg on S3 → Trino
- Path B (CDC): Postgres (OLTP orders) → Debezium → Kafka → Spark Structured Streaming (upsert) → Iceberg on S3 → Trino
- Shared layers: dbt (Trino, later Snowflake) → data quality + freshness SLO → Airflow → text-to-SQL agent with evals

To learn the current state, read the README, the ADRs in `docs/adr/` and the recent `git log`.
Progress and schedule are tracked outside this repo; do not add them here.

## Environment
- This machine is EC2 "ingest" (m7i-flex.large: 2 vCPU, 8 GB RAM), us-east-1. RAM is tight:
  Postgres, Kafka (KRaft), Schema Registry and Kafka Connect/Debezium all run here. Check `free -h`
  before starting new containers; never start heavy services "just to test".
- Swap: 4 GB `/swapfile` with `vm.swappiness=10` (persisted in `/etc/fstab` and `/etc/sysctl.d/99-swappiness.conf`).
  It is a safety net against OOM kills, not extra capacity: if swap is in use, something is too big.
- A second EC2 "process" will run Flink, Spark, Trino or Airflow — one at a time (compose profiles).
- Repo path: `/home/ubuntu/projetos/realtime-orders-platform`. Sessions from the Claude desktop app
  run in git worktrees under `.claude/worktrees/`, each on its own `claude/*` branch created from `main`.
- In a worktree, always run Docker Compose as
  `docker compose -p realtime-orders-platform --env-file /home/ubuntu/projetos/realtime-orders-platform/.env ...`
  so it reuses the same project, network and volumes, and finds `.env` (which is not in the worktree).
  Start only the service you changed (`up -d --no-deps <service>`); do not recreate postgres.
- Secrets live in `.env` (never commit it). Container ports bind to `127.0.0.1` only.
- Open psql with: `docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d orders'`
- Kafka (single-node KRaft, `apache/kafka`): containers use `kafka:29092`, the host uses `localhost:9092`.
  Run the CLI tools inside the container, and always override the heap: the container's
  `KAFKA_HEAP_OPTS` (1 GB for the broker) is inherited by `exec`, and a second 1 GB JVM would not fit
  in the 1.5 GB container limit. Examples:
  `docker compose exec -e KAFKA_HEAP_OPTS=-Xmx256m kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list`
  `docker compose exec -e KAFKA_HEAP_OPTS=-Xmx256m kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic <topic> --from-beginning --formatter-property print.key=true --formatter-property print.partition=true`

## Working rules
- One topic per PR, small diffs. Branch from `main`; never commit or push directly to `main`.
- Before opening a PR: run the tests, show the diff summary, and list any **removed lines** explicitly.
- Integration tests use the disposable `orders_test` database only. Never TRUNCATE/DROP the dev database.
- Do not weaken constraints (CHECK, NOT NULL, UNIQUE) or delete tests to make something pass — ask first.
- Relevant decisions become a short ADR (context, options, decision, consequences/what we lose).
- If a setup step is stuck for more than ~half a session, propose a simpler path and record it in an ADR.
- Ask before creating or changing any AWS resource, or anything that could cost money.
- Keep data volumes small (thousands of orders): the goal is the flow, not scale.
- When a PR changes something this file describes (environment, services, where things run, working rules),
  update CLAUDE.md in the same PR and call it out in the PR description.

## Docs
- Concept summaries live in `docs/concepts/` (one file per concept, 5 lines in English).

## SQL practice
Daily SQL exercises are saved in `sql/practice/`. When she asks for SQL help, guide her first
(hint → her attempt → feedback) instead of handing over the final query.
