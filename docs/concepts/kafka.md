# Kafka — partitions, keys, ordering, consumer groups, retention

1. Kafka is a durable, append-only log: a topic is split into partitions, every event gets an offset, and reading does not delete anything — each consumer group commits its own offsets, so data can be replayed.
2. Partitions are the unit of parallelism; the producer picks the partition by hash(key) % partitions, so the same key always lands on the same partition.
3. Ordering is guaranteed only within a partition: choose the finest key that keeps the order the business needs (order_id, driver_id), avoid hot keys, and size partitions up front, because adding partitions remaps keys.
4. A consumer group splits partitions among its consumers (one consumer per partition, so max parallelism = partitions); different groups read independently, and consumer lag is the main health metric.
5. Retention is either delete (by time or size, read or not) or compact (latest value per key, tombstones for deletes); keep days in Kafka, full history in the lakehouse, and alert on lag well before retention runs out.
