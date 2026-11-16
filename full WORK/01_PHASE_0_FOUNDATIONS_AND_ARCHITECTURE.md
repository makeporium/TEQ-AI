# Phase 0 - Foundations and Architecture

## Why this phase exists

Before writing ML code, decide how information will move through the project. CityPulse has many inputs, so one script should not directly call every other script.

## The simple architecture

```text
producer -> message stream -> processing -> decision -> API/database -> dashboard
```

A **producer** creates data. A camera worker, weather service, or GPS simulator can be a producer. A **consumer** reads that data. The dashboard is a consumer too, but it should receive cleaned decisions, not raw camera frames.

## What exists now

- React dashboard: `src/`
- FastAPI backend and WebSocket: `backend/`
- local SQLite database: `data/citypulse.db`
- recorded-video worker: `cctv/`
- Kafka and Spark starter files: `kafka/` and `spark/`

## What does not exist yet

Kafka and Spark are not in the active backend-to-dashboard path. The backend currently performs its own local loop.

## Try it

Run the backend, open `/docs`, and identify these paths: `/api/health`, `/api/incidents`, `/api/dispatch`, and `/ws/telemetry`.

Next: `02_PHASE_1_BIG_DATA_PROFILING_AND_CURATION.md`.
