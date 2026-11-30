# CityPulse Current Build Status

Last verified: 30 November 2026

## Live Verified Stack

| Component | Status | Runtime Evidence |
| --- | --- | --- |
| Apache Kafka 4.1.2 (KRaft) | Running natively on `:9092` | `kafka/run_local_kafka.py` formats KRaft storage and handles `cctv-events`, `weather-events`, `sensor-events`, `audio-events`, `gps-events`, and `fused-events` with real partitions & offsets. |
| PySpark 4.3.0 Structured Streaming | Running natively on JDK 24 + Windows | `spark/streaming_feature_join.py` uses `citypulse-winfs.jar` + cached `spark-sql-kafka-0-10_2.13:4.3.0` JARs (no `winutils.exe`), joins all 4 streams with a 2s epoch-bucket key + 30s bounds, and publishes `fused-events` via `VectorAssembler`. |
| FastAPI + WebSockets + SQLite | Running on `:8000` | Autoloads `.env`, connects to Kafka via `KafkaBridge`, computes corridor LSTM forecasts, signal preemption, OSM diversions, and pushes `INITIAL_STATE` + `TELEMETRY_SNAPSHOT`. |
| YOLOv8n + Video AI Inspector | Running | Class-agnostic NMS (`agnostic_nms=True`, `iou=0.55`) prevents single-vehicle dual-class self-overlap; Tab `04 VIDEO AI & YOLO INSPECTOR` exposes clip switcher, play/pause/step/prev/seek, threshold tuning, raw vs overlay split, and pairwise IoU breakdown. |
| 4 Trained ML Models | Loaded & active | Random Forest (`incident_probability`), XGBoost SMOTE severity, PyTorch LSTM corridor forecaster, TF-IDF + Logistic Regression SOS classifier (with OOV guard). |
| OSMnx Central Delhi Graph Router | Verified | MultiDiGraph `AtlasView` safe edge lookup, speed-weighted ETA calculation, localized incident zone penalty avoidance, and computed Dijkstra bypass diversions. |
| React + Vite Dashboard | Verified (`:5173`) | `oxlint` passes with 0 warnings / 0 errors; `vite build` succeeds cleanly. |

## Honest Source & Telemetry Labels

- **CCTV Vision:** Recorded MP4 clips replayed through YOLOv8n (`RoadAccidents` / `Normal Traffic`). Overlap flags are heuristic candidates requiring operator review.
- **Weather:** Live Open-Meteo New Delhi weather observations (cached fallback offline).
- **Road Loop Speeds, Acoustic dB & Ambulance GPS:** Simulated telemetry streams synchronized with corridor incident states and Dijkstra kinematics.
- **LSTM Traffic Forecaster:** Trained on synthetic speed sequences; fed live rolling corridor histories at runtime.

## Quick Verification URLs

- Backend Health: `http://127.0.0.1:8000/api/health`
- Fused Spark Stream Payload: `http://127.0.0.1:8000/api/kafka/latest-payload?topic=fused-events`
- Swagger API Docs: `http://127.0.0.1:8000/docs`
- React Dashboard: `http://localhost:5173/`
