# Phase 10 - Combining Different Sources

## What “multimodal” means

Different kinds of information are called modalities. A camera image, a GPS coordinate, weather numbers, audio, and text are different modalities.

## Why combine them?

One source can be wrong. A camera may be blocked, weather may be old, or a citizen report may be vague. Combining independent evidence can make a decision more reliable.

## A simple first fusion rule

Create a possible incident only when at least two trusted signals agree within a time and place window. Example:

```text
camera possible collision + speed drop within 5 minutes and 500 m -> review/incident candidate
```

## Current status

Apache Kafka `4.1.2` and PySpark `4.3.0` now fuse `cctv-events`, `weather-events`, `sensor-events`, and `audio-events` via a 2-second epoch bucket and `±30 s` window onto `fused-events`. Audio and road-sensor payloads remain synchronized simulator feeds alongside recorded CCTV replay and live Open-Meteo weather.

## Do next

Write down the input, timestamp, location, confidence, and source ID for every event. Test what happens if one source is missing or disagrees.

Next: `12_PHASE_11_VIVA_DEFENSE_AND_SCALE_VISION.md`.
