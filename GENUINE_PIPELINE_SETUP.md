# Running the Genuine Kafka & Spark Pipeline (Native Windows / KRaft)

## End-to-End Architecture

```text
Recorded CCTV Replay (YOLOv8n) + Live Open-Meteo Weather + Corridor Speed Sensors + Acoustic Telemetry
  -> Apache Kafka 4.1.2 KRaft (cctv-events, weather-events, sensor-events, audio-events, gps-events)
  -> Apache Spark 4.3.0 Structured Streaming (15s->2s epoch-bucket 4-stream join + MLlib VectorAssembler)
  -> Apache Kafka topic: fused-events
  -> FastAPI Kafka consumer (Random Forest, XGBoost SMOTE, PyTorch LSTM, TF-IDF NLP + OSM Dijkstra)
  -> SQLite history + WebSocket push -> React Dashboard & Tab 04 Video AI Inspector
```

Source disclosures remain explicitly shown across the UI and API:
- CCTV: recorded `.mp4` replay (`RoadAccidents` / `Normal Traffic`)
- Weather: live Open-Meteo API for New Delhi (with cached fallback)
- Ambulance GPS, corridor loop speeds, and acoustic dB telemetry: synchronized simulator feeds
- ML severity/collision candidates flagged by YOLO overlap require operator confirmation

## Runtime Prerequisites

- **Python 3.12** with packages in `requirements.txt` (`pyspark`, `kafka-python-ng`, `ultralytics`, `osmnx`, `fastapi`, etc.)
- **JDK 24** (`C:\Program Files\Java\jdk-24`, configured automatically by the launchers even if OS `JAVA_HOME` points elsewhere)
- **Apache Kafka 4.1.2** extracted under `tools/kafka/` (KRaft mode — no ZooKeeper or Docker Desktop required)
- **Pure-JVM Windows Hadoop Shim** prebuilt at `tools/hadoop-win/citypulse-winfs.jar` so Spark streaming checkpoints run cleanly without `winutils.exe`

## One-Click Start (Windows)

Run `START_SYSTEM.bat` to open all 4 services in separate terminal tabs:
1. `python kafka\run_local_kafka.py` — formats standalone KRaft storage once (`data/kafka-kraft-logs`) and launches Kafka 4.1.2 on port `9092` (invoking `java.exe -cp tools/kafka/libs/*` directly to avoid Windows CMD's 8191-char `kafka-run-class.bat` limit)
2. `python spark\streaming_feature_join.py` — joins `cctv-events`, `weather-events`, `sensor-events`, and `audio-events`, assembles 8-feature MLlib vectors, and writes to `fused-events` every 3 seconds
3. `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000` — reads `.env` (`KAFKA_ENABLED=true`, `SPARK_ENABLED=true`), runs YOLOv8n + ML inference + OSM Dijkstra routing
4. `npm run dev` — starts Vite React UI on `http://localhost:5173/`

## Manual Terminal Startup

### Terminal 1 — Apache Kafka 4.1.2 KRaft Broker
```powershell
python kafka\run_local_kafka.py
```

### Terminal 2 — PySpark 4.3.0 Structured Streaming Join
```powershell
python spark\streaming_feature_join.py
```

### Terminal 3 — FastAPI Backend
```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### Terminal 4 — Vite Frontend
```powershell
npm run dev -- --port 5173
```

## Verification Checks

1. Check `http://127.0.0.1:8000/api/health`: confirm `kafka_connected: true`, `spark_connected: true`, incrementing `kafka_published`, `kafka_consumed`, and `spark_fused_count`, plus all 4 models `true`.
2. Inspect `http://127.0.0.1:8000/api/kafka/latest-payload?topic=fused-events`: confirm `"transport": "apache_kafka"`, real `partition`, `offset`, `vector_size: 8`, and joined weather/sensor/audio/CCTV fields.
3. Open **Tab `04 VIDEO AI & YOLO INSPECTOR`** in the UI (`http://localhost:5173/`): switch between accident and normal clips, pause/step frame-by-frame, adjust confidence/IoU sliders, toggle raw vs annotated JPEG view, and verify live bounding boxes and pairwise IoU equations.
