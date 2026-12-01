# Phase 5 - Kafka and Docker From Zero

## What problem Kafka solves

Imagine a camera produces data while the dashboard is slow or the ML code restarts. Without a shared queue, data can be lost. Kafka keeps messages in named streams so producers and consumers can work independently.

## Five words to know

- **Topic:** a named stream, for example `cctv-events`.
- **Producer:** writes a message to a topic.
- **Consumer:** reads messages from a topic.
- **Partition:** one lane inside a topic that helps work happen in parallel.
- **Offset:** the number of a message inside a partition; it lets a consumer continue after restarting.

## What Docker does

Docker runs Kafka in an isolated container. This makes setup more repeatable than manually configuring Java and Kafka on Windows.

## What exists now

- `kafka/kraft-local.properties` and `kafka/run_local_kafka.py` run a single-node **Apache Kafka 4.1.2 KRaft** broker natively on Windows JVM port `9092` (avoiding Docker Desktop and ZooKeeper, and bypassing Windows CMD line-length limits in `kafka-run-class.bat`).
- `kafka/docker-compose.yml` provides an optional Docker Compose setup.
- `backend/kafka_bridge.py` and `backend/kafka_consumer.py` actively produce and consume across all 6 topics (`cctv-events`, `gps-events`, `weather-events`, `sensor-events`, `audio-events`, and `fused-events`) with live partition and offset tracking.

## Verification steps

1. Start Kafka via `python kafka\run_local_kafka.py` (or `START_SYSTEM.bat`).
2. Confirm `/api/health` reports `kafka_connected: true` and incrementing `kafka_published` / `kafka_consumed` counters.
3. Inspect topic partition/offset metadata via `/api/kafka/latest-payload?topic=fused-events` or Tab `02 KAFKA & SPARK PIPELINE`.

Next: `07_PHASE_6_SEVERITY_PREDICTION_AND_TABULAR_ML.md`.
