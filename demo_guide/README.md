# CityPulse (TEQ AI) — Teacher Demonstration & Viva Guide

This folder contains the complete, code-verified explanation and live click-by-click script for demonstrating **CityPulse (TEQ AI)** to your professor or external examiner.

Every file path, model accuracy, formula, threshold, and JSON example in these guides was verified directly against the running codebase and captured live from the local backend ([live_crash_incident_sample.json](./live_crash_incident_sample.json)).

---

## Files in This Folder

| File | What It Explains |
| :--- | :--- |
| [01_HOW_COLLISION_AND_LOCATION_ARE_FOUND.md](./01_HOW_COLLISION_AND_LOCATION_ARE_FOUND.md) | **Location + Video + YOLO Math:** Answers whether a random place/video is picked, how clips map to the 6 Central Delhi intersections, how `YOLOv8n` + `agnostic_nms=True` avoids false double boxes, and the exact pairwise IoU math (`0.1096 > 0.08`) with a live captured frame. |
| [02_DATASETS_SPARK_AND_SEVERITY_CALCULATION.md](./02_DATASETS_SPARK_AND_SEVERITY_CALCULATION.md) | **Datasets + Kafka/Spark + Severity Math:** Maps all datasets and live APIs to their exact models (RF `65.00%`, XGBoost SMOTE v2 `64.68%`, PyTorch LSTM `MAE 3.66 km/h`, TF-IDF NLP `100%` curated), explains why 5 streams exist, how Spark joins 4 streams into `fused-events`, and walks through the exact severity escalation formula (`Lv.2 -> Lv.3`). |
| [03_LIVE_TEACHER_DEMONSTRATION_SCRIPT.md](./03_LIVE_TEACHER_DEMONSTRATION_SCRIPT.md) | **5-Minute Viva Script:** Word-for-word spoken narrative and click-by-click walkthrough (`TRIGGER CRASH CLIP` -> `GOD'S EYE MATH` -> `KAFKA & SPARK PIPELINE` -> `INTERSECTION SIGNALS AI` -> `YOLO INSPECTOR` -> `+5m TIME STEP` / `AUTO-DISPATCH`), Dijkstra routing math, Signal AI math, and Top 8 Viva Q&As. |
| [04_COMPLETE_CODEBASE_AND_VIVA_FILE_MAP.md](./04_COMPLETE_CODEBASE_AND_VIVA_FILE_MAP.md) | **Viva File Locator & Code Map:** Direct `"You used XYZ -> open THIS file + line"` cheat sheet, folder-by-folder breakdown of all active Python/React/Kafka/Spark/ML files, and a list of libraries/caches/legacy files to safely ignore. |
| [05_DATASET_EXTRACTION_AND_ANALYSIS.md](./05_DATASET_EXTRACTION_AND_ANALYSIS.md) | **Dataset Extraction & Feature Engineering:** How the 200k-row US Accidents Parquet, 20k-row NLP corpus, LSTM speed sequences, CCTV videos, Open-Meteo weather, and OSM graph were extracted, cleaned, balanced (SMOTE), and why. |
| [06_KAFKA_AND_SPARK_CODE_EXPLAINED.md](./06_KAFKA_AND_SPARK_CODE_EXPLAINED.md) | **Kafka & PySpark (Zero-to-Code):** Plain-English analogy + block-by-block walkthrough of `kafka/run_local_kafka.py`, `backend/kafka_bridge.py`, and `spark/streaming_feature_join.py` (watermarks, 2s buckets, 4-way join, VectorAssembler). |
| [07_ML_MODELS_YOLO_AND_DIJKSTRA_EXPLAINED.md](./07_ML_MODELS_YOLO_AND_DIJKSTRA_EXPLAINED.md) | **ML Models, YOLOv8 IoU & Dijkstra Algorithms:** Code + math breakdown for YOLOv8n (`agnostic_nms`), Random Forest, XGBoost SMOTE + escalation rules, PyTorch LSTM, TF-IDF NLP, OSM Dijkstra, `35×` diversion, and Green-Wave signals. |
| [live_crash_incident_sample.json](./live_crash_incident_sample.json) | Real JSON payload captured from `POST /api/demo/control` (`trigger_crash`), `/api/cctv/current`, and `/api/incidents` for `INC-CCTV-0106`. |
| [live_telemetry_snapshot.json](./live_telemetry_snapshot.json) | Full live telemetry snapshot including `intersection_state` queue formulas and Kafka/Spark `fused-events` record. |

---

## Visual Diagrams & Captured Evidence (`images/`)

- `images/live_yolo_crash_frame.jpg` — Real YOLOv8n-annotated crash frame from `RoadAccidents010_x264.mp4` (`CAM-DEL-IG-01`, `OVERLAP IoU=0.11`).
- `images/diagram_1_yolo_iou_and_camera_mapping.png` — Video pool -> Delhi intersection mapping -> Pairwise IoU math -> `cctv-events`.
- `images/diagram_2_5_streams_and_severity_formula.png` — 5 Streams -> PySpark 4-way join -> 4 ML/DL models -> Multimodal severity formula.
- `images/diagram_3_dijkstra_and_signals_flow.png` — Human review vs Auto-Dispatch -> Dynamic OSM Dijkstra -> Intersection Green-Wave Preemption.
- `images/ui_tab2_5_streams_funnel.png` — Reference UI capture of the 5-Stream + Spark Fused card strip.
- `images/ui_tab3_intersection_signals.jpg` — Reference UI capture of the Adaptive Intersection Signal controller.

---

## 60-Second Executive Summary for the Teacher

1. **Where do the place & video come from?** The backend monitors **6 fixed Central Delhi intersections** inside a real **6,792-node OpenStreetMap drive graph** (`DELHI_CAMERAS`), pre-warmed at startup so every camera immediately holds an annotated JPEG frame, and rotates a **27-clip mixed CCTV replay playlist** (15 accident `.mp4` + 12 normal `.mp4`). `Normal Road` clips feed density/LSTM queues only so they never trigger fake `[CRITICAL]` crash alarms.
2. **How is a collision detected?** Every tick, `yolov8n.pt` detects cars, motorcycles, buses, and trucks (`conf >= 0.25`, `agnostic_nms=True`). It computes **pairwise Intersection-over-Union (IoU)** between every pair of vehicles (`default threshold > 0.12`). On an overlap trigger, `collision_flag = True` and `anomaly_score = 0.88 + min(0.11, 0.1 * IoU)`.
3. **Why Kafka + Spark + 5 datasets?** A single camera overlap can be perspective occlusion. So **Apache Kafka** streams 5 independent signals (`cctv-events`, `weather-events` live from Open-Meteo, `sensor-events` corridor speeds, `audio-events` acoustic peak dB, and `gps-events` ambulance coordinates), and **PySpark Structured Streaming** inner-joins Streams 1–4 within a 2-second time bucket into an 8-feature vector (`fused-events`).
4. **How is Severity computed?** **XGBoost SMOTE v2** (trained on 200,000 US Accidents records) gives the baseline weather/time severity (`Low` to `Critical`). Then `_evaluate_multimodal_severity()` escalates severity when live vision IoU (`>= 0.88`), live corridor speed drop (`>= 45%`), or acoustic shock (`>= 90 dB`) corroborate an active crash.
5. **How do Live Traffic Dots & 6 Controlled Signals Work?**
   - **120 live vehicles** (`12` per corridor across **10 citywide OSM arterial polylines** spanning both the 6 CCTV intersections *and* non-camera corridors like Pusa Road/Karol Bagh, Mandi House, Pragati Maidan, Khan Market, Moti Bagh, AIIMS, RML, and South Extension) drive continuously via Leaflet Canvas (`Blue = Free-Flow`, `Amber = Stopped @ RED Signal`, `Red = Crash Jam <550m`, `Green = Diverted onto 35× OSM Bypass` strictly for corridors within `1.45 km` of the crash).
   - Signal RED queues and crash jams feed directly back into **PyTorch LSTM**, **Kafka/Spark Severity**, and **OSM Dijkstra edge weights (`<650m` congested corridors)**—and any intersection within `650m` of a dispatched ambulance's Dijkstra polyline flips automatically to **`GREEN WAVE PREEMPTION`**.
   - **God's Eye View** now includes Card 4 (**Affected Intersection Signal Controllers + Closed-Loop Algorithm Data**) alongside Severity, Spark, LSTM, and Dijkstra!
