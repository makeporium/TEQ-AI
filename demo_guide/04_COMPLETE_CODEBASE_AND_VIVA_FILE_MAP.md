# CityPulse (TEQ AI) — Complete Codebase Map & Viva File Locator

> **Purpose:** When an examiner or teacher asks *"You used **XYZ** — show me where it is written in your code"*, use this guide to open the exact file and line immediately, and know **which files are core vs. which folders are third-party libraries, temporary logs, caches, or legacy files you do NOT need to study.**

---

## 1. Quick Teacher Lookup ("You used XYZ — where is it in the code?")

| If Teacher Asks About... | Exact File to Open | Exact Class / Function / Lines | What It Does |
| :--- | :--- | :--- | :--- |
| **YOLOv8 Object Detection** | [cctv/yolo_accident_analyzer.py](../cctv/yolo_accident_analyzer.py) | `YoloAccidentAnalyzer._analyze_frame()` (`L382–395`), `VEHICLE_CLASSES` (`L20`), `yolov8n.pt` (`L40`) | Runs `self.model(frame, conf=self.conf_threshold, iou=0.55, agnostic_nms=True)` on `car`, `motorcycle`, `bus`, `truck` (`{2, 3, 5, 7}`). |
| **Crash Detection Math (Pairwise IoU)** | [cctv/yolo_accident_analyzer.py](../cctv/yolo_accident_analyzer.py) | `_analyze_frame()` (`L459–515`) | Computes Intersection-over-Union `inter_area / union_area` between every vehicle box pair; flags `collision_detected = True` when `iou > self.iou_threshold` and sets `anomaly_score = 0.88 + min(0.11, iou * 0.1)`. |
| **6 Delhi Cameras & 27-Clip Video Playlist** | [cctv/yolo_accident_analyzer.py](../cctv/yolo_accident_analyzer.py) | `DELHI_CAMERAS` (`L26–33`), `_prewarm_cameras()` (`L112`), `_discover_videos()` (`L134`) | Maps rotated CCTV clips (`All datasets/CCTV/RoadAccidents` + `Normal Road`) onto 6 Central Delhi junctions and pre-renders frames at boot. |
| **Apache Kafka Producer & Consumer** | [backend/kafka_bridge.py](../backend/kafka_bridge.py) | `KafkaBridge`, `TOPICS` (`L14–21`), `_ensure_topics()` (`L37`), `publish()` (`L52`), `_consume_forever()` (`L99`) | Creates 6 single-partition topics (`num_partitions=1`), publishes 5 input streams (`cctv`, `gps`, `weather`, `sensor`, `audio`), and consumes `fused-events` + input topics with live `partition` & `offset`. |
| **Windows Kafka KRaft Launcher** | [kafka/run_local_kafka.py](../kafka/run_local_kafka.py) & [kafka/kraft-local.properties](../kafka/kraft-local.properties) | `build_base_jvm_cmd()` (`L41`), `ensure_kraft_formatted()` (`L62`), `run_broker_once()` (`L115`) | Starts Kafka `4.1.2` KRaft directly with `java.exe -cp libs/*` so Windows never hits `cmd.exe`'s 8,191-char path limit, and auto-recovers corrupt logs. |
| **PySpark 4.3 Structured Streaming & 4-Stream Join** | [spark/streaming_feature_join.py](../spark/streaming_feature_join.py) | `read_topic()` (`L227–244`), 4-way join (`L254–348`), `VectorAssembler` (`L351–357`), `writeStream` (`L380–390`) | Reads 4 Kafka topics (`startingOffsets="latest"`), applies a `2 minutes` watermark, buckets into `2.0`s epochs (`time_bucket`), performs temporal (`±30s`) + spatial (`±0.08°`) inner joins, packs 8 features via MLlib `VectorAssembler`, and writes to `fused-events`. |
| **Windows Spark Filesystem Fix (`winutils` bypass)** | [spark/streaming_feature_join.py](../spark/streaming_feature_join.py) & `tools/hadoop-win/citypulse-winfs.jar` | `create_spark_streaming_pipeline()` (`L145–167`) | Uses `citypulse.hadoop.WinLocalFileSystem` so PySpark streaming checkpoints work natively on Windows without native Hadoop `winutils.exe` crashes. |
| **Open-Meteo Live Weather API** | [backend/weather_service.py](../backend/weather_service.py) | `LiveWeatherService.get_current_weather()` (`L35–95`) | Calls `https://api.open-meteo.com/v1/forecast` for New Delhi (`28.6139, 77.2090`) with 600s cache and converts units to `°F`, `mph`, `miles`, `inches`. |
| **ML Model 1: Random Forest (Incident Detection)** | Training: [ml/train_random_forest.py](../ml/train_random_forest.py) <br> Runtime: [backend/ml_inference.py](../backend/ml_inference.py) | `MLInferenceEngine.predict_incident()` (`L77–90`) | Trained on 200k US Accidents rows (`n_estimators=100, max_depth=14`, 12 weather/road/time features). Artifact: `ml/models/random_forest_incident_v1.pkl`. |
| **ML Model 2: XGBoost + SMOTE (Severity 1–4)** | Training: [ml/train_xgboost_smote.py](../ml/train_xgboost_smote.py) <br> Runtime: [backend/ml_inference.py](../backend/ml_inference.py) | `predict_severity()` (`L92–107`) & `CityPulseStreamEngine._evaluate_multimodal_severity()` ([backend/kafka_consumer.py](../backend/kafka_consumer.py#L397)) | Trained with SMOTE oversampling for minority Low/Critical classes (`xgboost_severity_v2_smote.pkl`). Live engine escalates baseline weather severity when YOLO IoU (`>= 0.88`), speed drop (`>= 45%`), or audio shock (`>= 90 dB`) triggers. |
| **ML Model 3: PyTorch LSTM (15-min Speed Forecast)** | Data Gen: [data/generate_speed_sequences.py](../data/generate_speed_sequences.py) <br> Training: [ml/train_lstm.py](../ml/train_lstm.py) <br> Runtime: [backend/ml_inference.py](../backend/ml_inference.py) | `TrafficLSTM` (`L17–33`), `forecast_speed()` (`L109–121`) | 2-layer LSTM (`hidden_size=48`) taking the last `5` speed readings (`/ 100.0`) to predict speed 15 minutes ahead (`lstm_traffic_v1.pt`). |
| **ML Model 4: TF-IDF + Logistic Regression (Citizen SOS NLP)** | Training: [ml/train_nlp.py](../ml/train_nlp.py) <br> Runtime: [backend/ml_inference.py](../backend/ml_inference.py) | `classify_text()` (`L123–156`), `POST /api/incidents/report` ([backend/routers/incidents.py](../backend/routers/incidents.py#L26)) | `TfidfVectorizer(max_features=5000, ngram_range=(1,2))` + `LogisticRegression` (`nlp_classifier_v1.pkl`) with out-of-vocabulary guard (`matched_tokens == 0`). |
| **OpenStreetMap Road Network & Dynamic Dijkstra** | [backend/graph_router.py](../backend/graph_router.py) | `DelhiGraphRouter._initialize_graph()` (`L24`), `compute_dijkstra_route()` (`L188`), `compute_diversion_corridor()` (`L302`) | Loads `data/delhi_osm_graph.graphml` (`6,792` nodes, `16,650` edges), picks min-weight parallel multi-edges (`_best_edge_attrs`), weights edges by `(length / speed) * rain_friction * incident_penalty`, and computes ambulance routes + `35×` diversion detours. |
| **Smart Traffic Signals & Green-Wave Preemption** | [backend/kafka_consumer.py](../backend/kafka_consumer.py) | `SIGNAL_JUNCTIONS` (`L40–47`), `_update_intersection_state()` (`L233–374`) | Controls 6 intersections (`NS` vs `EW` lights) from queues + LSTM speed, and flips any junction within `650m` of a dispatched ambulance's Dijkstra polyline to **`GREEN WAVE PREEMPTION`**. |
| **FastAPI Backend, REST Endpoints & WebSocket Push** | [backend/main.py](../backend/main.py) & [backend/websocket_manager.py](../backend/websocket_manager.py) | `lifespan()` (`L40–53`), `/api/health` (`L77`), `@app.websocket("/ws/telemetry")` (`L99`) | Starts `stream_engine.start()` + `kafka_bridge.consume()`, serves REST routers (`incidents`, `dispatch`, `metrics`, `cctv`), and broadcasts live JSON snapshots over WebSockets. |
| **SQLite Persistent Storage** | [backend/database.py](../backend/database.py) | `init_db()` (`L20`), `save_incident()` (`L65`), `save_dispatch()` (`L97`) | Persists incidents and dispatch history to `data/citypulse.db`. |
| **120 Moving Traffic Cars (Leaflet Canvas) & Red-Light Physics** | [src/hooks/useTrafficVehicles.js](../src/hooks/useTrafficVehicles.js) & [src/components/TrafficMapLayers.jsx](../src/components/TrafficMapLayers.jsx) | `useTrafficVehicles()` (`L188`), `TrafficVehiclesLayer`, `TrafficSignalsLayer` | Runs 120 live cars (`12 × 10` OSM corridors), stops cars at RED signals, jams cars within `550m` of crashes, and routes affected corridors along the green bypass. |
| **Map Compass & Directional Signal Road Arms** | [src/components/TrafficMapLayers.jsx](../src/components/TrafficMapLayers.jsx) & [src/components/CityOperationsMap.jsx](../src/components/CityOperationsMap.jsx) | `MapDirectionCompass`, `TrafficSignalsLayer`, `CityOperationsMap` | Renders the bottom-left 4-way `N/S/E/W` compass rose HUD plus red/green `↕NS` and `↔EW` road bars directly on each intersection. |
| **Audio Shock / Siren Browser Sound** | [src/utils/audioSynth.js](../src/utils/audioSynth.js) & [src/components/CityPulseStreams.jsx](../src/components/CityPulseStreams.jsx) | `playAcousticTelemetry()` (`L19`) | Synthesizes `SIM_URBAN_FLOW`, `SIM_SIREN_WAIL`, and `SIM_CRASH_DECEL` using the browser Web Audio API (`HEAR SOUND` / `LIVE SOUND ON`). |
| **One-Click Full System Launcher & Frontend Proxy** | [START_SYSTEM.bat](../START_SYSTEM.bat) & [vite.config.js](../vite.config.js) | `START_SYSTEM.bat` (`L29–55`), `vite.config.js` (`L14–23`) | Boots Kafka KRaft -> PySpark Streaming -> FastAPI (`:8000`) -> Vite (`:5173`), where Vite proxies `/api` and `/ws` directly to `127.0.0.1:8000`. |

---

## 2. Folder-by-Folder Breakdown of Every Important File

Think of the repository in **6 clean layers**. If you understand these files, you understand **100%** of CityPulse:

### A. Backend Engine (`backend/` & `cctv/`) — *The Brain*
1. [backend/main.py](../backend/main.py) — FastAPI entrypoint. Loads `.env`, initializes SQLite (`init_db()`), spawns the infinite telemetry loop (`stream_engine.start()`) + Kafka consumer (`kafka_bridge.consume()`), mounts the 4 API routers, and serves `/api/health` and `/ws/telemetry`.
2. [backend/kafka_consumer.py](../backend/kafka_consumer.py) — Core orchestrator (`CityPulseStreamEngine`). Every ~2.5s tick: advances YOLO CCTV frame, moves dispatched ambulances along Dijkstra coordinates, fetches Open-Meteo weather, updates LSTM forecasts + 6 traffic signals, publishes 5 topics to Kafka, ingests Spark's `fused-events`, escalates severity, computes diversions, writes `events_log`, and broadcasts `TELEMETRY_SNAPSHOT` over WebSockets.
3. [backend/kafka_bridge.py](../backend/kafka_bridge.py) — Wrapper around `kafka-python` (`KafkaAdminClient`, `KafkaProducer`, `KafkaConsumer`). Auto-creates the 6 topics (`num_partitions=1`) and tracks live `partition` + `offset` in `topic_offsets` across both produced and consumed messages.
4. [backend/ml_inference.py](../backend/ml_inference.py) — Loads all 4 trained ML/DL models at startup (`random_forest_incident_v1.pkl`, `xgboost_severity_v2_smote.pkl`, `lstm_traffic_v1.pt`, `nlp_classifier_v1.pkl`) and exposes `predict_incident()`, `predict_severity()`, `forecast_speed()`, and `classify_text()`.
5. [backend/graph_router.py](../backend/graph_router.py) — Loads the Central Delhi OSM road network (`data/delhi_osm_graph.graphml`), resolves parallel multi-edges (`_best_edge_attrs()`), and computes minimum-ETA ambulance paths (`compute_dijkstra_route()`) and civilian detours (`compute_diversion_corridor()`).
6. [backend/weather_service.py](../backend/weather_service.py) — Queries live Delhi weather from Open-Meteo (with 10-minute in-memory TTL cache + fallback defaults).
7. [backend/database.py](../backend/database.py) — SQLite schema (`incidents`, `dispatches`) and persistence helpers writing to `data/citypulse.db`.
8. [backend/websocket_manager.py](../backend/websocket_manager.py) — Maintains active WebSocket connections and fans out live snapshots (`ws_manager.broadcast()`).
9. **REST Routers (`backend/routers/`):**
   - [backend/routers/incidents.py](../backend/routers/incidents.py) — `/api/incidents`, `/api/incidents/history`, `/api/incidents/report` (Citizen SOS), `/api/incidents/{id}/notify-hospital`, `/api/events`, `/api/dispatches/history`.
   - [backend/routers/dispatch.py](../backend/routers/dispatch.py) — `/api/dispatch`, `/api/diversion`, `/api/intersection/state`, `/api/ambulances`.
   - [backend/routers/metrics.py](../backend/routers/metrics.py) — `/api/demo/control`, `/api/weather/current`, `/api/stream-metrics`, `/api/kafka/latest-payload`.
   - [backend/routers/cctv.py](../backend/routers/cctv.py) — `/api/cctv/videos`, `/api/cctv/switch`, `/api/cctv/control`, `/api/cctv/current`, `/api/cctv/frame`.
10. [cctv/yolo_accident_analyzer.py](../cctv/yolo_accident_analyzer.py) — Runs `yolov8n.pt` via Ultralytics + OpenCV, draws vehicle boxes and overlap zones, maintains per-camera frame caches for all 6 Delhi cameras, and exposes play/pause/step/threshold inspector controls.

### B. Big Data Streaming (`kafka/` & `spark/`) — *The Data Backbone*
1. [kafka/run_local_kafka.py](../kafka/run_local_kafka.py) — Launches Apache Kafka `4.1.2` KRaft broker (`localhost:9092`) natively using JDK 24 without Docker or long `.bat` classpaths; auto-formats storage on first run and resets corrupt logs if Windows closes mid-write.
2. [kafka/kraft-local.properties](../kafka/kraft-local.properties) — Broker config (`process.roles=broker,controller`, `num.partitions=1`, listeners `:9092` & `:9093`, log path).
3. [spark/streaming_feature_join.py](../spark/streaming_feature_join.py) — Standalone PySpark `4.3` Structured Streaming job subscribing to `cctv-events`, `weather-events`, `sensor-events`, `audio-events`, running the windowed 4-way join + MLlib `VectorAssembler`, and writing to `fused-events`.

### C. Offline ML Training & Dataset Preparation (`ml/` & `data/`) — *Run Once Beforehand*
*(These scripts are **not** executed during the live server run — you ran them earlier to produce the saved model files inside `ml/models/` and datasets inside `data/`.)*

| Script | Reads | Produces (Loaded at Runtime) |
| :--- | :--- | :--- |
| [data/prepare_us_accidents.py](../data/prepare_us_accidents.py) | `All datasets/US Accidents Dataset/part1.csv` | `data/accidents_clean.parquet`, `data/nlp_corpus.parquet` |
| [data/generate_speed_sequences.py](../data/generate_speed_sequences.py) | Synthetic multi-corridor diurnal + jam generator | `data/speed_sequences.npz` |
| [ml/train_random_forest.py](../ml/train_random_forest.py) | `data/accidents_clean.parquet` | `ml/models/random_forest_incident_v1.pkl` |
| [ml/train_xgboost_smote.py](../ml/train_xgboost_smote.py) | `data/accidents_clean.parquet` (+ SMOTE resampling) | `ml/models/xgboost_severity_v2_smote.pkl` |
| [ml/train_lstm.py](../ml/train_lstm.py) | `data/speed_sequences.npz` | `ml/models/lstm_traffic_v1.pt` |
| [ml/train_nlp.py](../ml/train_nlp.py) | `data/nlp_corpus.parquet` | `ml/models/nlp_classifier_v1.pkl` |

Also kept in `data/`:
- `data/delhi_osm_graph.graphml` — Cached OpenStreetMap road graph (`6,792` nodes, `16,650` edges) downloaded via OSMnx so Dijkstra runs offline in `<50 ms`.
- `data/citypulse.db` — SQLite runtime database.

### D. Active React Frontend (`src/`) — *The Live Dashboard*
1. **Entry & Layout:**
   - [src/main.jsx](../src/main.jsx) -> mounts [src/App.jsx](../src/App.jsx) (holds live state synced from WebSocket `lastMessage`, switches across the 4 tabs: `live`, `pipeline`, `intersection`, `yolo`, and wires all dispatch/diversion/demo callbacks).
   - [src/index.css](../src/index.css) & [src/App.css](../src/App.css) — Tailwind v4 styling + grid/arch blueprint theme.
2. **Services, Hooks & Audio:**
   - [src/services/apiService.js](../src/services/apiService.js) — All REST `fetch('/api/...')` calls.
   - [src/hooks/useWebSocket.js](../src/hooks/useWebSocket.js) — Connects to `ws://<host>:8000/ws/telemetry` with exponential backoff reconnect.
   - [src/hooks/useTrafficVehicles.js](../src/hooks/useTrafficVehicles.js) — Continuous `requestAnimationFrame` simulation driving 120 live vehicles across 10 OSM corridors with red-light queues, crash deceleration, and diversion bypass.
   - [src/utils/audioSynth.js](../src/utils/audioSynth.js) — Web Audio API sound synthesizer for telemetry events.
3. **Active UI Components (`src/components/`):**
   - **Header & Controls:** [Header.jsx](../src/components/Header.jsx) (4 top tabs, backend/Kafka/Spark status pill, live clock, `+5m TIME STEP`, `TRIGGER CRASH CLIP`, `SPEED 1x..4x`, `AUTO-DISPATCH` toggle, `REPORT CITIZEN SOS`).
   - **Tab 01 (`01 CITY OPERATIONS MAP`):**
     - Left panel: [LiveEventLog.jsx](../src/components/LiveEventLog.jsx) (`ALL / INCIDENTS / DISPATCH / TRAFFIC / SYSTEM` feed).
     - Center map: [CityOperationsMap.jsx](../src/components/CityOperationsMap.jsx) + [TrafficMapLayers.jsx](../src/components/TrafficMapLayers.jsx) (Leaflet map, 120 canvas cars, 6 controlled intersection cross-arms + pills, bottom-left 4-way compass, 6 CCTV camera markers, incidents, ambulances, diversion polyline, AIIMS marker, legend).
     - Right panel: [IncidentResponsePanel.jsx](../src/components/IncidentResponsePanel.jsx) (switches cleanly between selected incident or clicked camera JPEG view, manual ambulance Dispatch, Dijkstra Diversion, Hospital Reserve Bay, and `GOD'S EYE MATH`).
     - Bottom strip: [CityPulseStreams.jsx](../src/components/CityPulseStreams.jsx) (6 stream cards including `HEAR SOUND` button) + [DataPipelineFlow.jsx](../src/components/DataPipelineFlow.jsx) (live Sensor -> Kafka -> Spark -> ML -> Dijkstra -> Actions flow).
   - **Tab 02 (`02 KAFKA & SPARK PIPELINE`):** [BackendPipelineInternals.jsx](../src/components/BackendPipelineInternals.jsx) (5 subtabs: Kafka topics & live offsets, Spark spatial-temporal join parameters, 4 ML model metrics + dataset breakdown, Dijkstra cost formula, and live JSON topic payload inspector + video quick-switcher).
   - **Tab 03 (`03 INTERSECTION SIGNALS AI`):** [IntersectionSimulation.jsx](../src/components/IntersectionSimulation.jsx) (multi-junction adaptive signal map + queue cards + Force N/S / E/W / Auto AI controls + bottom-left compass).
   - **Tab 04 (`04 VIDEO AI & YOLO INSPECTOR`):** [YoloVideoInspector.jsx](../src/components/YoloVideoInspector.jsx) (frame-by-frame play/pause/step/seek debugger, confidence & IoU threshold sliders, bounding-box & pairwise IoU inspection table).
   - **Modals:**
     - [IncidentAuditModal.jsx](../src/components/IncidentAuditModal.jsx) (`GOD'S EYE MATH` printable incident trace & dispatch breakdown)
     - [NodeInspectorModal.jsx](../src/components/NodeInspectorModal.jsx) (deep-dive modal for camera/signal/incident/LSTM inspection)
     - [CitizenSosModal.jsx](../src/components/CitizenSosModal.jsx) (`REPORT CITIZEN SOS` modal testing NLP Model 4 live)

### E. Launchers, Dependencies & Docs (Root & `demo_guide/`, `docs/`)
- [START_SYSTEM.bat](../START_SYSTEM.bat) — Main startup script launching Kafka, Spark, FastAPI, and Vite.
- [vite.config.js](../vite.config.js) — Port `5173` dev server + `/api` & `/ws` proxy to FastAPI `:8000`.
- [package.json](../package.json) — Frontend packages (`react`, `leaflet`, `react-leaflet`, `tailwindcss`, `vite`, `oxlint`).
- [requirements.txt](../requirements.txt) — Python dependencies (`fastapi`, `uvicorn[standard]`, `pyspark`, `kafka-python-ng`, `ultralytics`, `torch`, `xgboost`, `scikit-learn`, `osmnx`, `networkx`, etc.).
- [.env](../.env) & [.env.example](../.env.example) — `KAFKA_ENABLED`, `SPARK_ENABLED`, `KAFKA_BOOTSTRAP_SERVERS`, etc.
- `demo_guide/` (`README.md`, `01_HOW_COLLISION_AND_LOCATION_ARE_FOUND.md`, `02_DATASETS_SPARK_AND_SEVERITY_CALCULATION.md`, `03_LIVE_TEACHER_DEMONSTRATION_SCRIPT.md`, and this file `04_COMPLETE_CODEBASE_AND_VIVA_FILE_MAP.md`) — Study notes & live viva scripts.
- `docs/` (`00_ORIENTATION_AND_SYLLABUS.md` .. `15_PHASE_14_IEEE_FINAL_PROJECT_RESEARCH_PAPER.md`) — Phase-by-phase curriculum & report writeups.

---

## 3. What You Should IGNORE (Libraries, Temp Caches, Logs & Unused Legacy Files)

Do **not** waste time studying or opening any of these in front of a teacher:

| Path / File | What It Actually Is | Safe to Ignore? |
| :--- | :--- | :--- |
| `node_modules/` | Downloaded npm JavaScript packages (React, Leaflet, Vite, Tailwind). | **Yes — third-party libraries.** |
| `tools/kafka/` | Extracted Apache Kafka `4.1.2` Java server binaries (JAR files & `.bat` scripts). | **Yes — third-party Java binary.** |
| `tools/hadoop-win/src/` & `classes/` | Source/class staging for the tiny Windows Hadoop filesystem JAR (`citypulse-winfs.jar`). | **Yes — Windows compatibility shim.** Only mention it if asked how Spark runs on Windows. |
| `data/ivy_cache/`, `cache/` | Auto-downloaded Spark-Kafka Maven JARs (`spark-sql-kafka-0-10`) & OSMnx HTTP download cache. | **Yes — auto-generated cache.** |
| `data/kafka-kraft-logs/`, `data/kafka-logs/`, `data/spark_checkpoints/` | Live Kafka broker segment/metadata logs and Spark micro-batch state checkpoints. | **Yes — runtime state on disk.** |
| `dist/`, `__pycache__/`, `*.pyc` | Compiled Python bytecode & production `vite build` output bundle. | **Yes — build artifacts.** |
| `All datasets/` | Raw `.mp4` CCTV clips and gigabyte US Accidents CSVs + helper splitter `divide.py`. | **Yes — raw data files** (except knowing the dataset names). |
| `public/cctv_live_frame.jpg` & `data/kafka_telemetry_dump.jsonl` | Overwritten JPEG snapshot & optional JSONL dump generated while running. | **Yes — runtime output.** |
| `src/components/ControlPanel.jsx`, `DashboardStats.jsx`, `IncidentFeed.jsx`, `MapSimulation.jsx` | **Unused legacy v1 MVP components** replaced by `CityOperationsMap`, `IncidentResponsePanel`, `LiveEventLog`, `CityPulseStreams`, and `DataPipelineFlow`. Not imported anywhere in `App.jsx`. | **Yes — old unused UI files.** |
| `src/services/mockEngine.js` | Offline-only placeholder seed (`generateIncident`, `generateAmbulance`) used only for the split-second before WebSocket connects. | **Yes — offline fallback only.** |
| `ml/train_xgboost.py` | Earlier imbalanced `v1` training script; replaced in runtime by [ml/train_xgboost_smote.py](../ml/train_xgboost_smote.py) (`v2_smote`). | **Yes — superseded by SMOTE v2.** |
| `kafka/docker-compose.yml` & `kafka/kafka_producer_simulator.py` | Optional Docker setup and standalone producer test script (live production telemetry is published by `backend/kafka_consumer.py` -> `kafka_bridge.py`). | **Yes — optional standalone tools.** |
| `CityPulse_Methodology_Results_Conclusion.docx`, `Resume.tex`, `Resume2.tex`, `project_architecture_audit_and_plan.json` | Report/resume documents and an earlier architecture planning JSON note — not part of application execution. | **Yes — reference/docs only.** |
