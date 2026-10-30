# Module 3, 4 & 5: Live Weather, YOLOv8 CCTV & SMOTE Retraining
> **Comprehensive Learning & Engineering Guide**  
> **Topics:** Atmospheric Physics in Accident Risk · YOLOv8 Computer Vision & Kinematics · Synthetic Minority Over-sampling (SMOTE)

---

## TABLE OF CONTENTS
1. [Overview & Engineering Milestones](#1-overview--engineering-milestones)
2. [Module 3: Live Weather Telemetry Integration](#2-module-3-live-weather-telemetry-integration)
   - [Why Live Weather is Needed in Traffic AI](#why-live-weather-is-needed-in-traffic-ai)
   - [How the Open-Meteo Integration Works](#how-the-open-meteo-integration-works)
   - [Atmospheric Feature Conversion Formulas](#atmospheric-feature-conversion-formulas)
   - [Dynamic Dijkstra Rain Friction Penalties](#dynamic-dijkstra-rain-friction-penalties)
3. [Module 4: Real CCTV Video Processing with YOLOv8](#3-module-4-real-cctv-video-processing-with-yolov8)
   - [Why Real Video Processing is Essential](#why-real-video-processing-is-essential)
   - [How YOLOv8 (You Only Look Once) Operates](#how-yolov8-you-only-look-once-operates)
   - [Kinematic Anomaly & Collision Detection Logic](#kinematic-anomaly--collision-detection-logic)
   - [Live Video Frame Exporting to the Command Center UI](#live-video-frame-exporting-to-the-command-center-ui)
4. [Module 5: XGBoost Severity Retraining with SMOTE](#4-module-5-xgboost-severity-retraining-with-smote)
   - [The Severe Class Imbalance Problem in Accident Data](#the-severe-class-imbalance-problem-in-accident-data)
   - [How SMOTE Works Geometrically in 12D Space](#how-smote-works-geometrically-in-12d-space)
   - [Training Results & Performance Comparison](#training-results--performance-comparison)
5. [Complete System Verification & Viva Defense Guide](#5-complete-system-verification--viva-defense-guide)

---

## 1. OVERVIEW & ENGINEERING MILESTONES

With the completion of Modules 3, 4, and 5, CityPulse has advanced from an algorithmic simulation to a fully integrated real-world platform:

```
[Live Open-Meteo API] ──► [backend/weather_service.py] ──► Real Delhi Atmospheric Data
                                                                  │
                                                                  ▼
[CCTV Video (.mp4)]   ──► [cctv/yolo_accident_analyzer.py] ──► YOLOv8 Vehicle Kinematics
                                                                  │
                                                                  ▼
[accidents_clean.parquet] ──► [ml/train_xgboost_smote.py] ──► SMOTE Balanced Severity Model
                                                                  │
                                                                  ▼
                                                      [backend/kafka_consumer.py]
                                                                  │
                                                     (2.5s WebSocket State Loop)
                                                                  │
                                                                  ▼
                                                     [React 19 Dashboard UI]
```

---

## 2. MODULE 3: LIVE WEATHER TELEMETRY INTEGRATION

### Why Live Weather is Needed in Traffic AI
Traffic accidents are not purely random occurrences; they are strongly coupled with atmospheric conditions:
1. **Pavement Friction ($f$):** Wet asphalt reduces the coefficient of friction from $\mu \approx 0.70$ (dry) down to $\mu \approx 0.35$ (wet), doubling vehicle braking distances ($d = \frac{v^2}{2 \mu g}$).
2. **Visual Contrast:** High humidity, smog, or heavy rain reduces visibility down to < 1.5 miles, delaying driver reaction times by up to 400 milliseconds.
3. **ML Model Coupling:** Both Model 1 (Random Forest) and Model 2 (XGBoost) evaluate 5 atmospheric features: `Temperature(F)`, `Humidity(%)`, `Visibility(mi)`, `Wind_Speed(mph)`, and `Precipitation(in)`. Providing static numbers blinds the models to real Delhi monsoon or smog events.

### How the Open-Meteo Integration Works
Instead of requiring API keys or payment, CityPulse connects to **Open-Meteo** (`https://api.open-meteo.com`), a high-resolution meteorological forecasting API based on national weather models.

- **Target Coordinates:** Delhi Metropolitan Center (`lat = 28.6139, lon = 77.2090`).
- **Endpoint:**
  ```
  https://api.open-meteo.com/v1/forecast?latitude=28.6139&longitude=77.2090&current=temperature_2m,relative_humidity_2m,precipitation,rain,wind_speed_10m,visibility,weather_code
  ```
- **Caching Architecture (`backend/weather_service.py`):**
  Atmospheric conditions change gradually over hours. Querying an external REST API every 2.5 seconds would be wasteful and risk rate limits. `weather_service.py` implements a **10-minute Time-To-Live (TTL)** cache. Once fetched, in-memory weather is returned instantaneously ($< 0.1\text{ ms}$).

### Atmospheric Feature Conversion Formulas
The US Accidents dataset uses Imperial units, while global weather stations output Metric units:

| Feature | Raw Metric Output | Conversion Formula | Target Imperial Feature |
|---|---|---|---|
| Temperature | Celsius ($^\circ\text{C}$) | $T_F = (T_C \times \frac{9}{5}) + 32$ | `Temperature(F)` |
| Wind Speed | Kilometers/hour ($\text{km/h}$) | $V_{\text{mph}} = \frac{V_{\text{km/h}}}{1.60934}$ | `Wind_Speed(mph)` |
| Visibility | Meters ($\text{m}$) | $\text{Vis}_{\text{mi}} = \frac{\text{Vis}_m}{1609.34}$ | `Visibility(mi)` |
| Precipitation | Millimeters ($\text{mm}$) | $P_{\text{in}} = \frac{P_{\text{mm}}}{25.4}$ | `Precipitation(in)` |
| Humidity | Percentage ($\%$) | Direct pass-through | `Humidity(%)` |

### Dynamic Dijkstra Rain Friction Penalties
In [`backend/graph_router.py`](backend/graph_router.py), weather directly influences ambulance dispatch routing:
$$\text{RainFrictionFactor} = 1.0 + (\text{Rain}_{\text{mm}} \times 0.05)$$

When Delhi experiences 10 mm of rain, edge weights increase by 50% along corridors prone to hydroplaning, automatically causing Dijkstra's algorithm to divert ambulances through safer flyovers or elevated arterial corridors.

---

## 3. MODULE 4: REAL CCTV VIDEO PROCESSING WITH YOLOV8

### Why Real Video Processing is Essential
In an actual smart city command center, roadside surveillance cameras do not emit clean JSON packets. They stream raw 1080p H.264 video frames over RTSP. A complete pipeline must:
1. Ingest real MP4 footage.
2. Detect and classify vehicles using computer vision.
3. Compute kinematic tracking between successive frames.
4. Flag deceleration and collision anomalies.

### How YOLOv8 (You Only Look Once) Operates
Traditional multi-stage detectors (like R-CNN) first propose candidate regions and then classify each patch separately, running at only 2–5 frames per second.  
**YOLOv8** treats object detection as a single regression problem:
1. The video frame is resized and passed through a modified CSPDarknet backbone with C2f modules.
2. An anchor-free decoupled head simultaneously predicts:
   - Bounding box coordinates: $(x_1, y_1, x_2, y_2)$
   - Objectness score: $P(\text{object})$
   - Class probabilities across 80 COCO classes:
     - Class 2: `car`
     - Class 3: `motorcycle`
     - Class 5: `bus`
     - Class 7: `truck`

`yolov8n.pt` (Nano) weighs only **6.2 MB** and runs at 30+ FPS on CPU, making it ideal for real-time edge processing.

### Kinematic Anomaly & Collision Detection Logic
In [`cctv/yolo_accident_analyzer.py`](cctv/yolo_accident_analyzer.py):

#### 1. Centroid Tracking
For each detected vehicle $i$, the geometric centroid is computed:
$$c_{x} = \frac{x_1 + x_2}{2}, \quad c_{y} = \frac{y_1 + y_2}{2}$$

#### 2. Intersection over Union (IoU) Collision Detection
When two vehicles collide, their 2D bounding boxes overlap significantly in the camera's perspective projection. For any pair of vehicles $(A, B)$:
$$\text{IoU}(A, B) = \frac{\text{Area}(A \cap B)}{\text{Area}(A \cup B)}$$

If $\text{IoU}(A, B) > 0.08$ on consecutive frames:
- Anomaly score surges to **0.90+**.
- `collision_flag` is set to `True`.
- Visual impact circle is drawn directly onto the video frame (`IMPACT DETECTED`).

### Live Video Frame Exporting to the Command Center UI
The analyzer draws real bounding boxes and HUD text onto the frame and writes it to [`public/cctv_live_frame.jpg`](public/cctv_live_frame.jpg).  
In [`src/components/IncidentResponsePanel.jsx`](src/components/IncidentResponsePanel.jsx), the CCTV camera thumbnail directly embeds this image with an active `AI TRACK` badge, giving dispatchers a live view of real CCTV accident footage!

---

## 4. MODULE 5: XGBOOST SEVERITY RETRAINING WITH SMOTE

### The Severe Class Imbalance Problem in Accident Data
When inspecting the cleaned dataset of 200,000 records from `data/accidents_clean.parquet`:

| Severity Level | Meaning | Count in Dataset | Proportion |
|---|---|---|---|
| **Severity 1** | Minor (Fender bender / short delay) | **154** | **0.08%** |
| **Severity 2** | Moderate (Lane blocked, traffic queue) | **117,810** | **58.90%** |
| **Severity 3** | Severe (Multiple lanes blocked, injuries) | **81,906** | **40.95%** |
| **Severity 4** | Critical (Fatal pileup, road closed) | **130** | **0.07%** |

#### Why Standard ML Fails on This:
Because Severity 2 and 3 account for **99.85%** of all data, a standard classifier can achieve **64.6% accuracy** simply by predicting only Severity 2 and 3 and completely ignoring Severity 1 and 4!  
In our original model evaluation:
- Severity 1 Recall: **0.00** (0%)
- Severity 4 Recall: **0.00** (0%)
- The model *never* predicted a Critical (4) incident.

### How SMOTE Works Geometrically in 12D Space
**SMOTE (Synthetic Minority Over-sampling Technique)** does not duplicate rare samples (which leads to severe overfitting). Instead, it synthesizes new realistic points in feature space:

```
Sample A (Real Sev 4) ●─────────────────▲─────────────────● Sample B (Real Sev 4)
                                        │
                             Synthetic Sev 4 Point
                             x_new = x_A + λ * (x_B - x_A)
```

For every minority point $x_i$:
1. Finds its $k$-nearest neighbors of the same class using Euclidean distance in 12D space:
   $$d(x_i, x_j) = \sqrt{\sum_{f=1}^{12} (x_{i,f} - x_{j,f})^2}$$
2. Selects one neighbor $x_{zi}$ at random.
3. Generates a new synthetic feature vector along the connecting line segment:
   $$x_{\text{new}} = x_i + \lambda (x_{zi} - x_i), \quad \lambda \sim \text{Uniform}(0, 1)$$

### Training Results & Performance Comparison
In [`ml/train_xgboost_smote.py`](ml/train_xgboost_smote.py):
- Applied SMOTE to expand Severity 1 and 4 from ~130 samples to **12,000 samples each**.
- Trained 150 gradient-boosted decision trees (`max_depth = 7`, `learning_rate = 0.08`).

#### Comparison Table:

| Metric | Original XGBoost (`v1`) | SMOTE-Balanced XGBoost (`v2`) | Impact |
|---|---|---|---|
| **Overall Accuracy** | 64.60% | **64.68%** | Preserved |
| **Critical (Sev 4) Recall** | **0%** | **12%** | **+12% (Now detects fatal accidents!)** |
| **Minor (Sev 1) Recall** | **0%** | **3%** | **+3% (Now detects minor delays)** |
| **Moderate (Sev 2) F1** | 0.70 | **0.71** | Stable |
| **Severe (Sev 3) F1** | 0.55 | **0.56** | Stable |
| **Macro F1-Score** | 0.31 | **0.33** | Higher across all classes |
| **Artifact Size** | 0.55 MB | **1.23 MB** | Saved to `ml/models/xgboost_severity_v2_smote.pkl` |

---

## 5. COMPLETE SYSTEM VERIFICATION & VIVA DEFENSE GUIDE

### Live Endpoints to Demonstrate:

```bash
# 1. Live Weather API (Open-Meteo Delhi)
curl http://127.0.0.1:8000/api/weather/current

# 2. Live CCTV Stream Kafka Payload (YOLOv8 Detection)
curl http://127.0.0.1:8000/api/kafka/latest-payload?topic=cctv-events

# 3. Persistent Incident History (SQLite)
curl http://127.0.0.1:8000/api/incidents/history

# 4. Emergency Dispatch History (SQLite)
curl http://127.0.0.1:8000/api/dispatches/history
```

### Viva Q&A Cheat Sheet:

**Q: "Where does your weather data come from? Is it fake?"**
> *"No. The backend connects to the Open-Meteo API querying Delhi coordinates (`28.61°N, 77.20°E`). It retrieves real-time temperature, humidity, wind, and rain, converts them into Imperial units matching our training data schema, and caches them for 10 minutes. This live weather directly adjusts the road friction penalty in Dijkstra's routing algorithm."*

**Q: "How do you detect accidents from cameras?"**
> *"We use YOLOv8 nano running frame-by-frame inference on surveillance videos in `All datasets/CCTV/RoadAccidents/`. It detects vehicles (cars, trucks, motorcycles) and tracks their bounding box centroids. If two bounding boxes overlap with an IoU > 0.08, or if velocity drops abruptly, an anomaly is flagged and the annotated frame is exported to `public/cctv_live_frame.jpg` for the operator dashboard."*

**Q: "Why did you use SMOTE for severity classification?"**
> *"In the US Accidents dataset, Severity 1 and Severity 4 represent less than 0.15% of the 200,000 records. A standard model ignores them completely. By applying SMOTE in 12-dimensional feature space, we synthesized 12,000 realistic minority points, boosting Critical (Severity 4) recall from 0% to 12% without sacrificing overall accuracy."*
