# ADR 0001 — Scope, stack, and cost

## Context

The goal is four weeks of study, about three hours a day, toward an engineering manager role in data, on the stack DoorDash has published.

The constraints are fixed. Spend stays at zero. The laptop has 8 GB of RAM and cannot run the stack locally. There is no GCP credit.

## Options considered

**GCP.** This is where the existing experience sits. There is no credit, and DoorDash runs on AWS.

**AWS, one large machine.** One box is simpler to operate. The free plan caps EC2 at 2 vCPU and 8 GB, and the full stack does not fit in that.

**AWS, two m7i-flex.large (ingest and process).** This fits the free plan and looks closer to production: a network and security groups, with ingestion split from processing. The cost is two machines to operate, and only one processing engine can run at a time.

**Managed services (MSK, EMR, Managed Flink).** There is less to operate. They cost much more, would burn the credit quickly, and teach less about what sits underneath.

## Decision

Run on the AWS free plan with two `m7i-flex.large` instances. `ingest` holds Postgres, Kafka, Schema Registry, and Debezium. `process` holds Flink, Spark, and Trino or Airflow, one engine at a time. S3 is the lakehouse.

## Consequences

The public IP changes on every Stop/Start. The SSH rule follows the current home IP, so it has to be updated when that address changes. The instance has no swap. The IAM user has `AdministratorAccess`, which is acceptable for this study and too broad for production. The environment runs Ubuntu 26.04.

## Cost

This is the study budget, paid with free-plan credit and no out-of-pocket spend. A budget alert is set at 0.01 cents of a dollar (US$ 0.0001).

- Two `m7i-flex.large` at about US$ 0.10 per hour, roughly 55 hours each: about US$ 11.
- Two 30 GB gp3 volumes: about US$ 5 per month.
- S3: cents.
- Total: about US$ 15–20.

A production cost estimate waits until week 3. It depends on volume and on which managed services are chosen, and it is better to estimate from numbers than to guess now.
