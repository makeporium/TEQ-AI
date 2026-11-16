# Phase 9 - Spark Streaming in Simple Words

## What Spark is for

Spark helps process very large data or continuous streams. It can group events into short time windows, combine streams, and recover work after a restart.

For this project, Spark should combine nearby camera, weather, and audio events that happened around the same time.

## Important words

- **Micro-batch:** a small group of recent messages processed together.
- **Event time:** when an event happened.
- **Watermark:** a rule for how long to wait for late messages.
- **Join:** combine related rows from two streams.
- **Checkpoint:** saved progress used after a restart.

## What exists now

`spark/streaming_feature_join.py` contains a starter Spark job that reads three Kafka topics and joins them by time/location.

## Current limitation

It is not installed/running here. It expects fields that do not exactly match the Kafka producer. It prints output to the console and does not send anything to FastAPI or the dashboard.

## Do next

First make Kafka work. Then use two topics only, define one shared schema, add a checkpoint, and write joined events to a clear sink that the backend can read.

Next: `11_PHASE_10_MULTIMODAL_SENSOR_FUSION.md`.
