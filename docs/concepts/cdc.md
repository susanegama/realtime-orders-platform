# CDC — log-based change data capture (Postgres + Debezium)

1. Log-based CDC reads the database transaction log instead of polling by `updated_at`: it captures deletes and every intermediate state, adds little load on the source and delivers changes within seconds.
2. Postgres needs `wal_level=logical`, a publication (which tables) and a replication slot (the LSN the consumer has confirmed); Debezium runs on Kafka Connect, decodes the WAL with `pgoutput` and writes one topic per table.
3. An initial snapshot emits the existing rows (`op=r`) and then streams from the slot; each event has `before`, `after`, `op` (c/u/d) and source metadata (LSN, txId); the Kafka key is the table's primary key, deletes are followed by a tombstone, and `REPLICA IDENTITY FULL` makes `before` carry the whole old row instead of only the key.
4. The slot keeps WAL until the consumer confirms it, so a stopped connector can fill the source database's disk: alert on slot lag and connector status, and cap retained WAL with `max_slot_wal_keep_size` (the trade-off is a new snapshot).
5. Ordering holds only per key, per partition, per topic: all changes of one order arrive in order, but order vs. delivery events across tables do not (an outbox table keyed by `order_id` fixes that); delivery is at-least-once, so consumers must be idempotent (upsert by key, apply only a higher LSN).
