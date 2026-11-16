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

`kafka/docker-compose.yml` describes one Kafka broker and Kafdrop (a web viewer). `kafka/kafka_producer_simulator.py` can generate test messages.

## Current limitation

Docker was not available during the audit. The FastAPI backend does not yet read Kafka topics, so this is starter code, not the active pipeline.

## First exercise after installing Docker

1. Start the compose file.
2. Run the producer.
3. Open Kafdrop and see topic messages.
4. Write one small consumer that prints message key, partition, and offset.
5. Restart it and prove that it can continue from an offset.

Next: `07_PHASE_6_SEVERITY_PREDICTION_AND_TABULAR_ML.md`.
