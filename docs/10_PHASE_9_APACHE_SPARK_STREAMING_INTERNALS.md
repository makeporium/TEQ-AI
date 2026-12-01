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

`spark/streaming_feature_join.py` runs natively on PySpark `4.3.0` + Java `24` (using `tools/hadoop-win/citypulse-winfs.jar` pure-JVM `WinLocalFileSystem` so checkpoints succeed without `winutils.exe`). It subscribes to `cctv-events`, `weather-events`, `sensor-events`, and `audio-events`, aligns them using a 2-second epoch bucket, `±30 s` time window, `2 min` watermark, and `±0.02°` spatial bounds, assembles 8-feature vectors via MLlib `VectorAssembler`, and writes every 3 seconds to Kafka `fused-events`, which FastAPI consumes cleanly.

## Current limitation

Audio and road-sensor inputs joined by Spark remain synchronized simulator feeds alongside recorded CCTV replay and live Open-Meteo weather.

## Do next

First make Kafka work. Then use two topics only, define one shared schema, add a checkpoint, and write joined events to a clear sink that the backend can read.

Next: `11_PHASE_10_MULTIMODAL_SENSOR_FUSION.md`.
