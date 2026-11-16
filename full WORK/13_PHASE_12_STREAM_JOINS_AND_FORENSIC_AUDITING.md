# Module 13: Big Data Stream-Stream Joins & Forensic Audit Architecture (Phase 12)

> *"In enterprise smart city platforms, incoming telemetry streams arrive asynchronously over disparate network interfaces: 30 FPS video frames, 1 Hz ambulance kinematics, 2-minute road sensors, and 10-minute meteorological feeds.  
> This module teaches you how to perform watermarked spatial-temporal joins using PySpark Structured Streaming, configure multi-topic Kafka ingestion in KRaft mode, and engineer a courtroom-admissible forensic incident audit engine."*

---

## 0. Theoretical Foundations & Architectural Overview

A production-grade Big Data Analytics (BDA) platform requires two coupled subsystems:
1. **The Ingestion & Aggregation Core (Kafka + Spark):** Decoupled multi-topic message brokers feeding distributed micro-batch streaming engines capable of processing 18,000+ events per second across multi-modal sensors.
2. **The Command & Audit Interface (React + SQLite):** A real-time operations console backed by forensic persistence where dispatchers and municipal investigators can inspect, audit, and print evidence dossiers of every detected collision.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       BIG DATA STREAMING ARCHITECTURE                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  [CCTV Streams]    ──► [Topic: cctv-events]    ──┐                          │
│  [GPS Fleets]      ──► [Topic: gps-events]     ──┼─► [PySpark Streaming]    │
│  [Weather Metar]   ──► [Topic: weather-events] ──┤   (Spatial-Temporal Join │
│  [Road Sensors]    ──► [Topic: sensor-events]  ──┘    + VectorAssembler)    │
│                                                              │              │
│                                                              ▼              │
│                                                     [ML Feature Vectors]    │
│                                                              │              │
│                                                              ▼              │
│                                                     [FastAPI / ML Serving]  │
│                                                              │              │
│                                            ┌─────────────────┴──────────┐   │
│                                            ▼                            ▼   │
│                                    [data/citypulse_audit.db]   [WebSocket]  │
│                                    (SQLite Audit Log)               │       │
│                                            │                        │       │
│                                            ▼                        ▼       │
│                                  [IncidentAuditModal]   ◄── [React Console] │
│                                  (PDF/Print Dossier)                        │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 1. PySpark Structured Streaming: Stream-Stream Joins & Watermarking

### A. The Challenge of Unbounded Temporal Joins
Joining two unbounded live streams is fundamentally different from joining two static SQL tables:
- Stream $A$ (CCTV collision event) arrives at $t = 19:45:00$.
- Stream $B$ (Road weather reading) might be delayed in network buffers and arrive at $t = 19:47:30$.

If Spark waited indefinitely for matching weather readings, its in-memory state store would grow infinitely until the cluster ran out of RAM (**OOM crash**).

### B. Mathematical Watermarking Formulation
A **Watermark** defines the maximum allowable delay for late-arriving events:

$$\text{Watermark} = \max(\text{EventTime}) - \tau_{\text{delay}}$$

where $\tau_{\text{delay}} = 10 \text{ minutes}$. Any late-arriving event with a timestamp older than the watermark is discarded from Spark's memory state store, bounding RAM usage to a deterministic limit:

```python
cctv_stream = cctv_df.withWatermark("timestamp", "10 minutes")
weather_stream = weather_df.withWatermark("timestamp", "10 minutes")
```

### C. Spatial-Temporal Window Joining Condition
Two events match if and only if:
1. **Temporal constraint:** Their timestamps fall within a 5-minute interval:
   $$\text{cctv\_time} \ge \text{weather\_time} - 5\text{ min} \quad \wedge \quad \text{cctv\_time} \le \text{weather\_time} + 5\text{ min}$$
2. **Spatial constraint:** The distance between the CCTV camera and weather station is within 500 meters ($\approx 0.005^{\circ}$):
   $$|\text{lat}_c - \text{lat}_w| \le 0.005 \quad \wedge \quad |\text{lng}_c - \text{lng}_w| \le 0.005$$

### D. PySpark Implementation (`spark/streaming_feature_join.py`)
```python
joined_stream = raw_cctv.join(
    raw_weather,
    expr("""
        cctv.timestamp >= weather.timestamp - interval 5 minutes AND
        cctv.timestamp <= weather.timestamp + interval 5 minutes AND
        abs(cctv.lat - weather.lat) <= 0.005 AND
        abs(cctv.lng - weather.lng) <= 0.005
    """),
    "inner"
).select(
    col("cctv.camera_id").alias("camera_id"),
    col("cctv.timestamp").alias("event_time"),
    col("cctv.anomaly_score").alias("cctv_anomaly"),
    col("cctv.collision_flag").alias("cctv_collision"),
    col("weather.temperature_f").alias("temperature_f"),
    col("weather.humidity_pct").alias("humidity_pct"),
    col("weather.visibility_mi").alias("visibility_mi"),
    col("weather.wind_speed_mph").alias("wind_speed_mph"),
    col("weather.precipitation_in").alias("precipitation_in")
)

# Assemble into ML feature vector
assembler = VectorAssembler(
    inputCols=["temperature_f", "humidity_pct", "visibility_mi", "wind_speed_mph", "precipitation_in"],
    outputCol="features"
)
assembled_stream = assembler.transform(joined_stream)
```

---

## 2. Apache Kafka Multi-Topic Architecture & KRaft Mode

### A. Dedicated Partitioning & Topic Design
The ingestion fabric utilizes Apache Kafka in KRaft mode (Kafka Raft Metadata mode, eliminating external ZooKeeper dependencies):

| Topic Name | Frequency | Key Schema | Downstream Consumer |
|---|---|---|---|
| `cctv-events` | 100 ms (10 FPS) | `camera_id` | PySpark Spatial Join |
| `gps-events` | 1.0 s | `ambulance_id` | Kinematics & Dispatch Engine |
| `weather-events` | 60 s | `station_id` | PySpark Spatial Join |
| `sensor-events` | 2.5 s | `sensor_id` | Traffic Congestion Predictor |
| `audio-events` | 1.0 s | `mic_id` | Acoustic Crash & Siren Listener |

### B. High-Availability Producer Engine (`kafka/kafka_producer_simulator.py`)
- Employs **confluent-kafka** / **kafka-python** when a broker is available on `localhost:9092`.
- Automatically activates an **autonomous append-only JSONL fallback log** (`data/kafka_telemetry_dump.jsonl`) when no external broker is reachable, guaranteeing zero failures during offline college evaluations.

### C. KRaft Mode Docker Compose (`kafka/docker-compose.yml`)
- Runs Kafka 3.7 with cluster ID `4L622nShTUiBenDuA5WR6g`.
- Includes **Kafdrop UI** exposed on `http://localhost:9000` for visual inspection of partition offsets, message payloads, and consumer lag.

---

## 3. Command Center Forensic Incident Audit & Dossier Engine

### A. Why Municipalities Require Incident Auditing
In emergency operations, detecting an accident is only half the battle. Municipal traffic authorities, insurance investigators, and hospital administrators demand a **post-incident forensic audit trail** proving:
1. What was the exact sensor state when the incident was detected?
2. Which ML model triggered the dispatch, and what were its confidence metrics?
3. What was the atmospheric visibility, pavement friction, and rainfall?
4. Which ambulance was dispatched, along what route, and what was the recorded response time?

### B. Component Architecture (`src/components/IncidentAuditModal.jsx`)
- **Visual Evidence Frame:** Direct frame capture from the real YOLOv8 detection (`public/cctv_live_frame.jpg`).
- **Atmospheric Readings:** Live Open-Meteo temperature, humidity, rainfall, and road surface grip.
- **AI Multi-Model Matrix:** Complete tabular breakdown of Random Forest, XGBoost SMOTE, PyTorch Bi-LSTM, and TF-IDF NLP predictions.
- **Dijkstra Route Logistics:** Assigned ambulance, hospital trauma bay reservation, ETA, and traversed distance.
- **Courtroom-Grade Print & PDF Export:** Dedicated `@media print` CSS stylesheet formatting the screen into an official monochromatic 8.5x11 inch police/medical investigation document via `window.print()`.

---

## 4. Key Viva Voce Questions & Answers

### Q1: "Why did you use PySpark Structured Streaming instead of simple Python loops?"
> **Answer:** "Python loops execute on a single core within a single GIL (Global Interpreter Lock). A municipal smart city deployment ingests thousands of concurrent video and sensor streams across dozens of intersections. PySpark Structured Streaming scales horizontally across a distributed cluster, providing fault-tolerant micro-batching, checkpointed state stores, and watermarked joins that prevent out-of-memory crashes when joining high-frequency video events with low-frequency weather data."

### Q2: "What is the function of a watermark in stream-stream joins?"
> **Answer:** "A watermark establishes a temporal deadline for state retention: $\text{Watermark} = \max(\text{EventTime}) - \tau_{\text{delay}}$. When joining streams, Spark must buffer records in memory waiting for matching timestamps from the other stream. Without a watermark, this memory buffer would grow indefinitely. With a 10-minute watermark, Spark deterministically evicts records older than 10 minutes, guaranteeing bounded memory usage."
