# Step 2: All Datasets, Kafka/Spark 4-Way Fusion, and Severity Calculation

When your teacher asks: **"Which datasets did you use for collision vs. severity vs. forecasting? Why are there 5 data streams in the UI? And show me step-by-step how Severity is calculated"**, use the exact numbers and pipeline below.

---

## Visual Overview

![Step 2: 5 Streams, Spark Join, 4 Trained Models, and Multimodal Severity Formula](./images/diagram_2_5_streams_and_severity_formula.png)

---

## 1. Exact Mapping: Which Dataset Was Used for Which Purpose?

| Component / Task | Dataset / Data Source (Exact File or API) | Scale / Volume | How It Is Used in CityPulse | Verified Metrics |
| :--- | :--- | :--- | :--- | :--- |
| **Visual Collision Heuristic** (`YOLOv8n`) | **UCF-Crime RoadAccidents & Normal Road** (`All datasets/CCTV/RoadAccidents`, `Normal Road`, `Testing_Normal_Videos_Anomaly`) | `256` total `.mp4` videos on disk (`150` Accident + `16` Normal + `90` Testing Normal); `27` loaded in active live loop | Pretrained `yolov8n.pt` (COCO classes `2,3,5,7`) detects vehicles frame-by-frame and computes pairwise IoU (`> 0.08`) -> feeds Stream 1 (`cctv-events`). | ~`17–29 FPS` (`34–55 ms` inference on CPU) |
| **Model 1: Incident Risk Probability** (`RandomForestClassifier`) | **US Accidents Dataset** (`All datasets/US Accidents Dataset/part1.csv` -> `data/accidents_clean.parquet` via `data/prepare_us_accidents.py`) | `200,000` cleaned tabular records (80/20 stratified split) | 12 weather + road + temporal features (`Temperature(F)`, `Humidity(%)`, `Visibility(mi)`, `Wind_Speed(mph)`, `Precipitation(in)`, `Traffic_Signal`, `Junction`, `Crossing`, `Is_Day`, `Hour`, `DayOfWeek`, `Month`). Target: `Severity >= 3`. | **Accuracy: `65.00%` (`0.64995`)**, **ROC-AUC: `0.7130`** |
| **Model 2: Base Severity (Lv.1–Lv.4)** (`XGBClassifier` + SMOTE v2) | Same `data/accidents_clean.parquet` rebalanced via `ml/train_xgboost_smote.py` | `200,000` rows. Original imbalance: Lv.1 `154`, Lv.2 `117,810`, Lv.3 `81,906`, Lv.4 `130`. Training-only SMOTE upsamples Lv.1 & Lv.4 to `12,000` each. | Evaluates multi-class probability distribution `[P(Low), P(Moderate), P(High), P(Critical)]` from environmental & temporal context on every candidate incident. | **Accuracy: `64.68%`**, **Macro-F1: `33.11%`** (honest reflection of ambient-weather predictability without impact kinematics) |
| **Model 3: 15-Min Speed Forecaster** (`PyTorch 2-Layer LSTM`) | **Synthetic Multi-Corridor Diurnal + Incident Bottleneck Series** (`data/generate_speed_sequences.py` -> `data/speed_sequences.npz`) | `49,920` sliding windows of shape `(5, 1)` -> target `t+15m` | Ingests the last 5 corridor speed readings (`5 × 5m = 25m` lookback) for each of the 5 Central Delhi corridors and predicts speed `15 min` ahead (`km/h`). | **MAE: `3.66 km/h`**, **RMSE: `5.77 km/h`** |
| **Model 4: Citizen SOS NLP Classifier** (`TF-IDF + LogisticRegression`) | **US Accidents `Description` + Normal Traffic Phrases** (`data/nlp_corpus.parquet` via `data/prepare_us_accidents.py`) | `19,609` texts (`9,609` emergency accident descriptions + `10,000` normal phrases; `5,000` 1–2 gram features) | Classifies bystander text inside `REPORT CITIZEN SOS` modal (`ml_inference.py` also guards against empty/out-of-vocabulary inputs with `matched_tokens == 0`). | Held-out corpus **Accuracy: `100.0%`** (reflects separation between US crash logs & curated routine sentences; real deployment requires local phrasing) |
| **Live Weather Telemetry** (Stream 2) | **Open-Meteo Forecast API** (`backend/weather_service.py` -> `api.open-meteo.com`, `lat=28.6139, lng=77.2090`) | Live HTTP poll, 10-minute RAM cache | Supplies real Delhi temperature, humidity, visibility, wind, precipitation to RF/XGBoost and `rain_friction_factor = 1 + rain_mm × 0.05` for Dijkstra. | Live API (`200 OK`) |
| **Road Routing Graph** | **OpenStreetMap Central Delhi Network** (`data/delhi_osm_graph.graphml` via `OSMnx`) | `6,792` nodes, `16,650` directed/multi edges | Computes weighted shortest-path ETA across all 5 ambulances and computes civilian diversion corridors avoiding incident radius. | Sub-50ms NetworkX Dijkstra |
| **Domain Context / EDA Reference** | `All datasets/NCRB_Indian_Road_Accidents_City_State.csv` | Indian state/city accident statistics | Used in exploratory analysis & IEEE project report to benchmark Indian vs. US urban accident trends. | Reference EDA CSV |

---

## 2. Why Are There 5 Datasets / Streams in Tab 02 (`CityPulseStreams.jsx`)?

Look at Tab 02 (**Section 04: Multi-Modal Datastreams -> PySpark 4-Way Feature Fusion**):

![UI View of the 5 Streams and Spark Joined Vector Card](./images/ui_tab2_5_streams_funnel.png)

Why not just detect a crash from Camera #1 alone? Because **single sensors fail in isolation**:
- A camera bounding box overlap (`cctv-events`) could just be one car passing visually behind another at an oblique angle.
- An acoustic spike (`audio-events`) could be thunder, construction, or a loud horn.
- A loop sensor slowdown (`sensor-events`) happens during ordinary rush hour too.

So every ~2.5 seconds, `backend/kafka_consumer.py` (`stream_engine.start()`) publishes **5 independent Kafka topics** to Apache Kafka 4.1.2 (KRaft):

1. `cctv-events`: `vehicles_detected`, `anomaly_score`, `collision_flag`, `camera_id`, `lat`, `lng`, `frame_num`
2. `weather-events`: Live Open-Meteo `temperature_f`, `humidity_pct`, `visibility_mi`, `wind_speed_mph`, `precipitation_in`
3. `sensor-events`: Corridor `observed_speed_kmh`, `speed_drop_pct`, `lstm_forecast_kmh` (simulated loop speeds modulated by nearby active incidents + LSTM)
4. `audio-events`: Simulated roadside mic `peak_db` (`65–74 dB` normal urban flow, `88.2 dB` dispatched ambulance siren, `96.4 dB` crash impact decel)
5. `gps-events`: Positions & statuses of the 5 ambulance units (`AMB-01`..`AMB-05`) patrolling Central Delhi's OSM graph

### What PySpark 4.3.0 Actually Does (`spark/streaming_feature_join.py`)
Spark Structured Streaming reads **Streams 1, 2, 3, and 4** continuously from Kafka (`startingOffsets="latest"`), applies a **2-minute event-time watermark**, buckets timestamps into **2-second BIGINT epochs** (`floor(unix_timestamp / 2.0)`), and performs a **4-way stateful inner stream join**:
- **Temporal guard:** `left.time_bucket = right.time_bucket` AND `±30 seconds` event-time window.
- **Spatial guard (`cctv` + `weather`):** `abs(cctv.lat - weather.lat) <= 0.08` and `abs(cctv.lng - weather.lng) <= 0.08` (~8–9 km bounding box covering Central Delhi).
- **Spark MLlib `VectorAssembler`:** Packs 8 numeric signals (`temperature_f`, `humidity_pct`, `visibility_mi`, `wind_speed_mph`, `precipitation_in`, `observed_speed_kmh`, `cctv_anomaly`, `acoustic_peak_db`) into a unified 8-element feature vector (`vector_size = 8`).
- Writes the fused JSON event to Kafka topic **`fused-events`**, which FastAPI consumes to trigger ML severity scoring. *(Meanwhile Stream 5 GPS feeds the ambulance Dijkstra router & signal preemption).*

---

## 3. Exact Severity Formula & Step-by-Step Worked Example

When FastAPI receives a colliding `fused-events` message (or `TRIGGER CRASH CLIP`), severity is **NOT** guessed randomly—it is computed in two deterministic stages inside `backend/kafka_consumer.py` (`_create_video_candidate` + `_evaluate_multimodal_severity`, lines 255–323):

### Stage A — Base ML Models (`Model 1 Random Forest` + `Model 2 XGBoost SMOTE v2`)
FastAPI builds a **12-feature vector** combining live Open-Meteo Delhi weather + effective clock hour/day/month:
- **Random Forest** outputs `incident_probability` (`rf_confidence %`).
- **XGBoost SMOTE v2** outputs 4 class probabilities `[P(Low), P(Moderate), P(High), P(Critical)]` and base class `xgb_base_level = argmax + 1`.

### Stage B — Multimodal Physical Escalation (`_evaluate_multimodal_severity`)
Because weather features alone cannot see a two-car smash, `_evaluate_multimodal_severity()` fuses XGBoost's atmospheric prior with physical impact signals:

1. **Start at XGBoost base:** `final_level = xgb_base_level`
2. **Escalate to High (`Lv.3`)** if ANY strong crash evidence is present:
   ```python
   if vision_anomaly_score >= 0.88 or speed_drop_pct >= 45.0 or acoustic_peak_db >= 90.0:
       final_level = max(final_level, 3)
   ```
3. **Escalate to Critical (`Lv.4`)** if multi-factor severe crash evidence is present:
   ```python
   if vision_anomaly_score >= 0.90 and (veh_count >= 3 or speed_drop_pct >= 60.0 or acoustic_peak_db >= 94.0):
       final_level = 4
   ```

### Live Captured Proof (`INC-CCTV-0106` from `live_crash_incident_sample.json`)
Look at the exact numbers recorded when `RoadAccidents010_x264.mp4` (`CAM-DEL-IG-01`, **India Gate C-Hexagon**) triggered:

1. **Inputs:**
   - Weather (Open-Meteo live Delhi): `70.7°F`, `57.0%` humidity, `4.7 mi` visibility, `1.1 mph` wind, `0.0 in` rain, Hour `12`, Day `Wed (2)`, Month `12`
   - Vision (YOLOv8n Frame 29): `anomaly_score = 0.891`, `IoU = 0.1096`
   - Spark / Corridor / Acoustic context: `speed_drop_pct = 61.5%` (`18.5 km/h`), `acoustic_peak_db = 95.8 dB`
2. **Model 1 (Random Forest):** Incident Risk Probability = **`33.4%`** (ambient clear afternoon weather looks calm!)
3. **Model 2 (XGBoost SMOTE v2) Base Probabilities:**
   - `Low: 0.1%`, **`Moderate: 67.8%`**, `High: 32.1%`, `Critical: 0.1%` -> **Base = `Moderate (Lv.2)`**
4. **Multimodal Escalation Check:**
   - `vision_anomaly_score = 0.891 >= 0.88` (True!), `speed_drop_pct = 61.5% >= 45.0%` (True!), `acoustic_peak_db = 95.8 >= 90.0` (True!) -> **Escalated to `High (Lv.3)`!**
   - Critical rule check: requires `vision_anomaly_score >= 0.90` (`0.891 < 0.90`, so stays **High (Lv.3)** rather than Critical).
5. **Final Recorded Verdict:** `severity = 3`, `severity_label = "High"`, saved to SQLite (`data/citypulse.db`) and broadcast over WebSocket `/ws/telemetry`, with **`AMB-01`** ranked fastest (`5.9 min`, `3,365m`, `29` OSM nodes).

> *(Notice also how if you inject a **Citizen SOS** text report via `REPORT CITIZEN SOS` in the header, Model 4 **TF-IDF + Logistic Regression** runs first, and critical words like `fatal`, `fire`, `flipped`, `unconscious`, `pileup`, `trapped` escalate directly to `Lv.4 Critical`.)*

---

## 4. Closed-Loop Integration: How Live Traffic Dots & Signal Queues Feed Every Algorithm

When your teacher asks: **"Are the moving car dots and intersection signals actually used by your ML models and Dijkstra, or just visual?"**, explain this **closed loop** implemented across [backend/kafka_consumer.py](../backend/kafka_consumer.py) and [backend/graph_router.py](../backend/graph_router.py):

1. **Signals & Queues -> Live Corridor Speeds:** Every 2.5s tick (`_refresh_corridor_forecasts`), each of the 5 corridors calculates `current_kmh` from:
   - Nearby crash impact (`< 700m`, mitigated `28%` once `diversion_enabled` shifts traffic onto the OSM bypass).
   - Live signal queue drag (`0.08 + 0.025 × queued_vehicles` when that junction's axis is `RED`, or `-0.05` flow boost under `GREEN WAVE PREEMPTION`).
2. **Corridor Speeds -> Model 3 (PyTorch LSTM):** Those exact speeds feed the 5-timestep input window `history_5_steps` into `ml_engine.forecast_speed()` to predict 15-minute corridor speed and delay.
3. **Speed Drop -> Kafka `sensor-events` -> PySpark -> Severity Escalation:** `speed_drop_pct` streams via Kafka into PySpark (`fused-events`) and triggers `_evaluate_multimodal_severity()` escalation when `speed_drop_pct >= 45%`.
4. **Corridor Speeds + Incidents -> OSM Dijkstra (`corridor_zones` `< 650m`):** `select_best_ambulance()` and `dispatch_ambulance()` pass `corridor_delays` directly into `delhi_router.compute_dijkstra_route()`, slowing down road edges near congested junctions so ambulances automatically route around live traffic bottlenecks—and preempt intersections within `650m` of the chosen route to `GREEN WAVE`.
