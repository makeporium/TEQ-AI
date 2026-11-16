# CityPulse Current Build Status

Last reviewed: 16 November 2026

## What runs locally

| Component | Status | Evidence / limit |
| --- | --- | --- |
| React dashboard | Working | `npm run build` passes. It receives backend snapshots by WebSocket. |
| FastAPI, WebSocket, SQLite | Working | API routes, browser push updates, and local incident/dispatch history exist. |
| Recorded CCTV + YOLO | Working as replay | Detects vehicles and emits a possible-collision heuristic. It is not a validated crash detector. |
| Delhi weather | Working when online | Open-Meteo data is cached locally. |
| Saved ML artefacts | Loaded locally | Severity, synthetic-speed forecast, and SOS-text models run. Their inputs/data limits are documented in the audit. |
| Road graph routing | Partial | Uses cached graph shortest paths. SOS selection compares route ETA. |

## What does not run end to end yet

| Component | Current state |
| --- | --- |
| Kafka | Producer and FastAPI consumer bridge are coded, but no Docker broker is available to verify the live connection. |
| Spark | Broker bridge and a Spark-to-`fused-events` path are coded, but no broker is available and Spark could not start on Java 24. |
| Audio and road sensors | No real source/model connected. |
| Civilian diversion | Static scenario graphic only. |
| Real traffic forecasting | Current LSTM was trained on synthetic speed sequences. |
| Validated accident detection | YOLO box overlap needs labelled evaluation before it can be called crash detection. |

## Current source labels in the dashboard

- CCTV: recorded-video replay
- Ambulance GPS: simulated fleet
- Weather: live Open-Meteo request
- Road sensors/audio: not connected
- Kafka/Spark: planned integration

## Run locally

```powershell
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
npm install
npm run dev
```

Open the URL printed by Vite. Open `http://127.0.0.1:8000/docs` to inspect backend endpoints.

For full evidence, known limitations, and repair priority, read [IMPLEMENTATION_AUDIT_2026-11-16.md](IMPLEMENTATION_AUDIT_2026-11-16.md).

To activate the genuine brokered path after Docker Desktop and Java 17/21 are available, read [GENUINE_PIPELINE_SETUP.md](GENUINE_PIPELINE_SETUP.md).
