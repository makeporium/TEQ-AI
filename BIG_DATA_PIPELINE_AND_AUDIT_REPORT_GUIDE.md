# Big Data Pipeline & Post-Incident Audit Guide
> **Topics:** PySpark Structured Streaming (Stream-Stream Spatial Joins) · Apache Kafka Multi-Topic Ingestion · Forensic Incident Audit & Dossier System

---

## TABLE OF CONTENTS
1. [Overview & Architectural Integration](#1-overview--architectural-integration)
2. [Big Data Layer 1: PySpark Structured Streaming](#2-big-data-layer-1-pyspark-structured-streaming)
   - [Why Spark Structured Streaming in Smart Cities?](#why-spark-structured-streaming-in-smart-cities)
   - [The Stream-Stream Join Problem & Watermarking](#the-stream-stream-join-problem--watermarking)
   - [Spatial-Temporal Window Joining Formulation](#spatial-temporal-window-joining-formulation)
   - [PySpark VectorAssembler Pipeline](#pyspark-vectorassembler-pipeline)
3. [Big Data Layer 2: Apache Kafka Multi-Topic Infrastructure](#3-big-data-layer-2-apache-kafka-multi-topic-infrastructure)
   - [Partitioning & Topic Design](#partitioning--topic-design)
   - [Python Kafka Producer Engine (`kafka/kafka_producer_simulator.py`)](#python-kafka-producer-engine-kafkakafka_producer_simulatorpy)
   - [Docker Compose Deployment (KRaft Mode + Kafdrop)](#docker-compose-deployment-kraft-mode--kafdrop)
4. [Command Layer: Forensic Incident Audit & Dossier System](#4-command-layer-forensic-incident-audit--dossier-system)
   - [Why Municipalities Require Incident Auditing](#why-municipalities-require-incident-auditing)
   - [Component Architecture (`src/components/IncidentAuditModal.jsx`)](#component-architecture-srccomponentsincidentauditmodaljsx)
   - [Print-Ready Styling & PDF Export Pipeline](#print-ready-styling--pdf-export-pipeline)
5. [Step-by-Step Implementation Checklist](#5-step-by-step-implementation-checklist)

---

## 1. OVERVIEW & ARCHITECTURAL INTEGRATION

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
│                                    [data/citypulse.db]         [WebSocket]  │
│                                    (SQLite Audit Log)               │       │
│                                            │                        │       │
│                                            ▼                        ▼       │
│                                  [IncidentAuditModal]   ◄── [React Console] │
│                                  (PDF/Print Dossier)                        │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. BIG DATA LAYER 1: PYSPARK STRUCTURED STREAMING

### Why Spark Structured Streaming in Smart Cities?
In urban environments, individual sensor streams arrive from different network interfaces at different rates:
- CCTV anomaly detections emit at **30 Hz**.
- Ambulance GPS units emit at **1 Hz**.
- Roadside loop detectors emit at **0.1 Hz**.
- Meteorological stations emit every **10 minutes**.

A machine learning model cannot make an accurate severity prediction from a CCTV collision alert alone without knowing:
1. What was the road speed on that specific corridor 2 minutes prior?
2. Was the pavement wet from monsoon rain?
3. What is the nearest available emergency vehicle?

**Apache Spark Structured Streaming** solves this through distributed stream-stream joins on micro-batches.

### The Stream-Stream Join Problem & Watermarking
Joining two unbounded live streams is fundamentally different from joining two static SQL tables:
- Stream $A$ (CCTV collision event) arrives at $t = 19:45:00$.
- Stream $B$ (Road weather reading) might be delayed in network buffers and arrive at $t = 19:47:30$.

If Spark waited forever for matching weather readings, its in-memory state store would grow infinitely until the cluster ran out of RAM (**OOM crash**).

#### The Mathematical Solution: Watermarking
A **Watermark** defines the maximum allowable delay for late data:
$$\text{Watermark} = \max(\text{EventTime}) - \text{AllowedLateDelay}$$

In PySpark:
```python
cctv_stream = cctv_df.withWatermark("cctv_time", "10 minutes")
weather_stream = weather_df.withWatermark("weather_time", "10 minutes")
```
Spark automatically evicts records from its internal state store once their event timestamp is older than the watermark, bounding RAM usage to a deterministic limit.

### Spatial-Temporal Window Joining Formulation
Two events match if and only if:
1. **Temporal constraint:** Their timestamps fall within a 5-minute interval:
   $$\text{cctv\_time} \le \text{weather\_time} + 5\text{ minutes} \quad \text{AND} \quad \text{weather\_time} \le \text{cctv\_time} + 5\text{ minutes}$$
2. **Spatial constraint:** The distance between the CCTV camera $(x_c, y_c)$ and the weather sensor $(x_w, y_w)$ is within 500 meters:
   $$D = 2R \arcsin\left(\sqrt{\sin^2\left(\frac{\Delta \phi}{2}\right) + \cos \phi_c \cos \phi_w \sin^2\left(\frac{\Delta \lambda}{2}\right)}\right) \le 0.5\text{ km}$$

### PySpark VectorAssembler Pipeline
Once the spatial-temporal join produces the combined row, Spark MLlib transforms the continuous and discrete fields into a unified feature tensor using `VectorAssembler`:

```python
from pyspark.ml.feature import VectorAssembler

assembler = VectorAssembler(
    inputCols=[
        "temperature_f", "humidity_pct", "visibility_mi", "wind_speed_mph",
        "precipitation_in", "traffic_signal_flag", "junction_flag",
        "crossing_flag", "is_day_flag", "hour", "day_of_week", "month"
    ],
    outputCol="features"
)
```
This output vector is passed directly to the model inference serving layer in sub-second latency.

---

## 3. BIG DATA LAYER 2: APACHE KAFKA MULTI-TOPIC INFRASTRUCTURE

### Partitioning & Topic Design
CityPulse utilizes 6 dedicated Kafka topics to isolate traffic types and guarantee in-order delivery per road corridor:

| Topic Name | Partition Key | Throughput | Retention | Payload Schema |
|---|---|---|---|---|
| `cctv-events` | `camera_id` | High (30 FPS/cam) | 24 Hours | Video YOLO bounding boxes, IoU collision score |
| `gps-events` | `vehicle_id` | Medium (1 Hz/unit) | 48 Hours | Ambulance coordinates, speed, Dijkstra ETA |
| `weather-events` | `station_id` | Low (0.001 Hz) | 7 Days | Temperature, rain mm, friction coefficient |
| `sensor-events` | `corridor_id` | Medium (0.1 Hz) | 3 Days | Inductive loop vehicle density, speed drops |
| `audio-events` | `microphone_id` | Event-driven | 24 Hours | Siren/screech acoustic classification |
| `accident-events` | `incident_id` | Low | 30 Days | Confirmed ML emergency dispatches |

### Python Kafka Producer Engine (`kafka/kafka_producer_simulator.py`)
This script acts as the multi-modal edge generator:
- Simulates 12 cameras across Delhi (Ring Road, Connaught Place, AIIMS flyover).
- Reads live Delhi weather from `backend/weather_service.py`.
- Generates JSON packets with partition keys and sends them to the respective topics.

### Docker Compose Deployment (KRaft Mode + Kafdrop)
For production deployment, Kafka is run in modern **KRaft mode** (Kafka Raft Metadata mode, completely eliminating the legacy Apache ZooKeeper dependency):
- **Container 1 (`kafka`):** Apache Kafka 3.7 running on port `9092`.
- **Container 2 (`kafdrop`):** Lightweight web UI running on port `9000` to inspect partitions, consumer offsets, and message payloads visually in the browser.

---

## 4. COMMAND LAYER: FORENSIC INCIDENT AUDIT & DOSSIER SYSTEM

### Why Municipalities Require Incident Auditing
When an accident occurs in a smart city, the data generated is legally and operationally critical:
- **Emergency Medical Services (EMS):** Needs proof of exact dispatch time, hospital pre-allocation, and route selection.
- **Traffic Police (Delhi Police):** Needs CCTV visual evidence, vehicle collision angles, and road signal status.
- **Insurance Adjusters & City Engineers:** Needs atmospheric conditions (rain friction) and baseline road congestion data.

### Component Architecture (`src/components/IncidentAuditModal.jsx`)
The modal is triggered when an operator clicks **`DOSSIER / AUDIT ➔`** in the response panel:
1. **Header Block:** Official seal, Incident Reference ID, classification badge (`CRITICAL / SEVERE`), and generation timestamp.
2. **Visual Evidence (YOLOv8 Snapshot):** Real annotated CCTV image with detected vehicles and collision markers.
3. **Machine Learning Evidence Matrix:**
   - Model 1 (Random Forest) Anomaly Confidence %
   - Model 2 (XGBoost v2 SMOTE) Urgency Level
   - Model 3 (PyTorch LSTM) 15-Minute Lookahead Speed
   - Model 4 (TF-IDF NLP) Emergency Flag
4. **Atmospheric Telemetry (Open-Meteo Live):** Delhi temperature, humidity, visibility, and rain friction coefficient.
5. **Dispatch & Route Logistics:** Assigned ambulance unit, Dijkstra shortest path distance, calculated ETA, and AIIMS Trauma Centre green corridor acknowledgment.
6. **Action Bar:** Instant `"Print / Export PDF Dossier"` calling `window.print()` with custom print stylesheets.

---

## 5. STEP-BY-STEP IMPLEMENTATION CHECKLIST

- [ ] **Step 1:** Create `spark/streaming_feature_join.py` with PySpark Structured Streaming joins and watermarking.
- [ ] **Step 2:** Create `kafka/kafka_producer_simulator.py` to stream multi-topic telemetry.
- [ ] **Step 3:** Create `kafka/docker-compose.yml` with KRaft Kafka and Kafdrop.
- [ ] **Step 4:** Build `src/components/IncidentAuditModal.jsx` with full print/export capabilities.
- [ ] **Step 5:** Wire the audit modal into `src/App.jsx` and `src/components/IncidentResponsePanel.jsx`.
- [ ] **Step 6:** Verify live in browser, test printing, and inspect generated reports!
