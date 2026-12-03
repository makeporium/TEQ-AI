# CityPulse (TEQ AI) — ML Models, YOLOv8 Vision & Dijkstra Routing Explained

> **Goal:** Simple, code-backed explanations of **how every AI model and routing algorithm works** in CityPulse, **why** each design choice was made, and **exact lines to show your teacher**.

---

## 1. Computer Vision (`cctv/yolo_accident_analyzer.py`)

### How `YOLOv8n` + Pairwise IoU Detects Collisions
1. **Model Used:** Pre-trained `yolov8n.pt` (Ultralytics Nano), filtered to COCO vehicle classes `{2: 'car', 3: 'motorcycle', 5: 'bus', 7: 'truck'}` (`VEHICLE_CLASSES`, `L20`).
2. **Why `agnostic_nms=True` (`L394`):**
   ```python
   results = self.model(
       frame, conf=self.conf_threshold, iou=0.55, agnostic_nms=True, verbose=False
   )[0]
   ```
   Without class-agnostic Non-Maximum Suppression, YOLO often labels the *same* SUV twice — once as `car` and once as `truck`/`bus` — at almost identical coordinates (`IoU ≈ 1.0`), creating fake self-collisions! Setting `agnostic_nms=True` suppresses cross-class duplicates on a single object.
3. **Pairwise Bounding-Box IoU (`L466–502`):**
   For every pair of detected vehicles $(A, B)$:
   $$\text{IoU} = \frac{\text{Area}(A \cap B)}{\text{Area}(A) + \text{Area}(B) - \text{Area}(A \cap B)}$$
   - Default threshold: `self.iou_threshold = 0.12` (adjustable live in Tab 04).
   - If `iou > self.iou_threshold`: `collision_detected = True`, red impact zone is shaded on the JPEG frame, and:
     $$\text{anomaly\_score} = 0.88 + \min(0.11,\ 0.1 \times \text{IoU})$$
   - **Normal Road Guard (`backend/kafka_consumer.py` `L451`):** Clips from `Normal Road/` drive traffic vehicle density and LSTM queues only (`if 'Normal' in vfile: return False`) so normal overlapping perspective traffic never raises `[CRITICAL]` crash alarms.

---

## 2. The 4 Trained ML/DL Models (`ml/` -> `backend/ml_inference.py`)

All 4 saved models are loaded once into memory at FastAPI startup via `ml_engine = MLInferenceEngine()` ([backend/ml_inference.py](../backend/ml_inference.py#L35-L75)).

### Model 1 — Random Forest (Incident Risk Confidence)
- **Training script:** [ml/train_random_forest.py](../ml/train_random_forest.py) -> `ml/models/random_forest_incident_v1.pkl`
- **Task:** Binary classification (`Severity >= 3` -> `1` Major Incident vs `< 3` -> `0` Routine).
- **Features (`12`):** `Temperature(F)`, `Humidity(%)`, `Visibility(mi)`, `Wind_Speed(mph)`, `Precipitation(in)`, `Traffic_Signal`, `Junction`, `Crossing`, `Is_Day`, `Hour`, `DayOfWeek`, `Month`.
- **Hyperparameters (`L41–48`):** `n_estimators=100`, `max_depth=14`, `min_samples_split=10`, `min_samples_leaf=4`.
- **Runtime inference (`predict_incident()`, `backend/ml_inference.py` `L77–90`):** Uses sensitivity threshold `proba[1] >= 0.45` and returns `rf_confidence` (`%`).

### Model 2 — XGBoost + SMOTE v2 + Multimodal Fusion (Severity `1..4`)
- **Training script:** [ml/train_xgboost_smote.py](../ml/train_xgboost_smote.py) -> `ml/models/xgboost_severity_v2_smote.pkl`
- **Why SMOTE was needed:** Raw US Accidents data had `58.9%` Moderate and `40.9%` High, but only `~0.07%` Low and `~0.06%` Critical. We split 80/20 first and applied **`SMOTE(k_neighbors=5)` only on training data** (`L54–63`) to boost Low & Critical to `12,000` samples each (`objective='multi:softprob', num_class=4, n_estimators=150, max_depth=7, learning_rate=0.08`).
- **Why overall accuracy is ~64.68% (and NOT 99%):** Weather and time-of-day alone cannot tell apart a minor scrape from a fatal crash in identical weather.
- **How CityPulse fixes that live (`_evaluate_multimodal_severity()` in [backend/kafka_consumer.py](../backend/kafka_consumer.py#L397)):**
  XGBoost outputs baseline environmental severity (`Low/Moderate/High/Critical`). Then live sensor rules escalate it if real-time telemetry confirms a crash:
  - High YOLO IoU (`>= 0.88`) + multiple vehicles / severe speed drop (`>= 45%`) / acoustic shock (`>= 90 dB`) elevates `Moderate (2)` -> **`High (3)`** or **`Critical (4)`**.

### Model 3 — PyTorch 2-Layer LSTM (15-Min Traffic Speed Forecast)
- **Training script:** [ml/train_lstm.py](../ml/train_lstm.py) -> `ml/models/lstm_traffic_v1.pt`
- **Architecture (`TrafficLSTM`, `ml_inference.py` `L17–33`):**
  - `nn.LSTM(input_size=1, hidden_size=48, num_layers=2, batch_first=True, dropout=0.1)`
  - Fully connected head: `Linear(48 -> 32) -> ReLU -> Linear(32 -> 1)`
  - Trained for `12` epochs with `MSELoss` & `Adam(lr=0.003)` on `data/speed_sequences.npz` (`SPEED_MAX = 100.0` normalization).
- **Runtime inference (`forecast_speed()`, `L109–121`):**
  Takes the **last 5 speed readings** (`t-4 .. t`), normalizes `/ 100.0`, predicts normalized speed **15 minutes ahead**, scales `* 100.0`, and clips to `[5.0, 90.0] km/h`.
- **Closed-loop coupling:** In `_refresh_corridor_forecasts()` (`backend/kafka_consumer.py` `L162`), red signal queues + nearby incidents reduce the corridor's current speed window *before* feeding it into the LSTM — so signal backups directly worsen the 15-minute forecast!

### Model 4 — TF-IDF + Logistic Regression (Citizen SOS NLP)
- **Training script:** [ml/train_nlp.py](../ml/train_nlp.py) -> `ml/models/nlp_classifier_v1.pkl`
- **Pipeline:** `TfidfVectorizer(max_features=5000, ngram_range=(1, 2), stop_words='english', sublinear_tf=True)` -> `LogisticRegression(C=2.0, max_iter=300)`.
- **Runtime OOV Guard (`classify_text()`, `ml_inference.py` `L123–156`):**
  - Rejects texts shorter than 3 chars (`text_too_short`).
  - Checks `matched_tokens = vec.nnz`: if `0` vocabulary words match (`no_recognized_vocabulary`), immediately returns `is_emergency=False, confidence=0.0` instead of letting the logistic regression intercept guess!

---

## 3. Graph Routing, Diversions & Adaptive Signals

### A. Dynamic OSM Dijkstra (`backend/graph_router.py`)
1. **Road Network:** `data/delhi_osm_graph.graphml` (`6,792` intersections/nodes, `16,650` directed road edges) loaded via `osmnx` (`_initialize_graph()`, `L24`).
2. **MultiDiGraph Handling (`_best_edge_attrs()`, `L181–186`):** OpenStreetMap allows parallel road edges between two intersections `(u, v)`. `_best_edge_attrs` picks the minimum-weight edge so lengths and ETAs are never distorted.
3. **Dynamic Edge Weight Formula (`compute_dijkstra_route()`, `L213–264`):**
   For every edge $(u, v)$ in the graph:
   $$\text{Weight}(u, v) = \left(\frac{\text{Length}_m}{\max(\text{LocalSpeed}_{m/s},\ 2.0)}\right) \times \text{RainFriction} \times \text{LocalPenalty}$$
   - **Live Corridor Congestion (`< 650m`):** If an edge midpoint sits within `0.65 km` of a slow corridor (`tz_speed < local_speed`), `local_speed` drops smoothly (`L230–238`).
   - **Incident Proximity Penalty (`< 550m`):** Edges within `0.55 km` of an active crash get penalized by `1.0 + prox * (severity * 0.75)` (`L241–250`).
   - **Civilian Diversion Mode (`avoid_zone < 450m`):** `compute_diversion_corridor()` (`L302`) passes `avoid_zone` so any edge within `450m` of the crash gets a **`35.0×` penalty** (`L256–257`), forcing `nx.shortest_path(..., weight='weight')` to plot a genuine surrounding-street detour (`~1.1 km` N/W entry to S/E exit)!
4. **Ambulance Selection (`select_best_ambulance()`, `backend/kafka_consumer.py` `L660`):** Runs Dijkstra across all available patrolling units (`AMB-01`..`AMB-05`) and picks the unit with the **minimum travel-time ETA**, not just straight-line distance.

### B. Multi-Junction Signal AI & Green-Wave Preemption (`backend/kafka_consumer.py` `L233–374`)
For all **6 Central Delhi intersections** (`SIGNAL_JUNCTIONS`, `L40–47`):
1. **Priority 1 — Green-Wave Preemption:** Checks if any `Dispatched` ambulance's upcoming Dijkstra route polyline passes within **`650m`** of the intersection. If yes, aligns the ambulance's travel axis (`NS` vs `EW`) to **`GREEN`** immediately!
2. **Priority 2 — Operator Manual Override:** Respects manual Force N/S or Force E/W clicks from the map or Tab 03.
3. **Priority 3 — Diversion Hold:** If diversion is active near an incident, holds the crash-facing primary axis **`RED`** to steer civilian flow onto the bypass.
4. **Priority 4 — Adaptive Queue Balancing:** Compares estimated `ns_queue` vs `ew_queue` (derived from live YOLO vehicle count + LSTM corridor delay) and gives **`GREEN`** to the heavier queue.
