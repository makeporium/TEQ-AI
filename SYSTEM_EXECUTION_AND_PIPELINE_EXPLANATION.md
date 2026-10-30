# CityPulse / TEQ — System Execution & Engineering Guide
> **Purpose:** Detailed walkthrough of everything built after the implementation plan, the exact inner mechanics of the running system (heartbeat loops, data intervals, model handoffs, Dijkstra routing, and WebSocket sync), and educational deep-dives for the next implementation steps.

---

## TABLE OF CONTENTS
1. [Chronological Ledger: Everything Built After the Plan](#1-chronological-ledger-everything-built-after-the-plan)
2. [How the System Actually Works (The 2.5-Second Heartbeat Engine)](#2-how-the-system-actually-works-the-25-second-heartbeat-engine)
3. [The 4-Model Inference Pipeline (Step-by-Step Data Flow)](#3-the-4-model-inference-pipeline-step-by-step-data-flow)
4. [Dijkstra Dynamic Routing on Delhi's OSM Road Graph](#4-dijkstra-dynamic-routing-on-delhis-osm-road-graph)
5. [Frontend Live Synchronization via WebSockets](#5-frontend-live-synchronization-via-websockets)
6. [Next Steps — Why They Are Needed & How to Code Them](#6-next-steps--why-they-are-needed--how-to-code-them)

---

## 1. CHRONOLOGICAL LEDGER: EVERYTHING BUILT AFTER THE PLAN

After we finalized the architectural audit and plan, here is the exact sequence of engineering work completed:

```
[Raw 3.05 GB CSV] ──► [prepare_us_accidents.py] ──► [accidents_clean.parquet (200k)]
                                                └──► [nlp_corpus.parquet (19.6k)]
                                                
[Corridor Simulator] ──► [generate_speed_sequences.py] ──► [speed_sequences.npz (49.9k)]

[Training Pipeline] ──► Model 1: Random Forest  ──► random_forest_incident_v1.pkl (9.04 MB)
                    ──► Model 2: XGBoost        ──► xgboost_severity_v1.pkl (0.55 MB)
                    ──► Model 3: PyTorch LSTM   ──► lstm_traffic_v1.pt (122.8 KB)
                    ──► Model 4: TF-IDF + LogReg──► nlp_classifier_v1.pkl (0.18 MB)

[OSM Network Graph] ──► OSMnx / NetworkX        ──► delhi_osm_graph.graphml (6,792 nodes)

[FastAPI Backend]   ──► ml_inference.py + graph_router.py + kafka_consumer.py + REST/WS routers

[React Frontend]    ──► useWebSocket hook + apiService.js + Live Map Polylines + Header Badge
```

### Table of Generated Files & Artifacts

| Category | File Created / Modified | Size / Scope | Real Role |
|---|---|---|---|
| **Data** | [`data/prepare_us_accidents.py`](data/prepare_us_accidents.py) | 4.6 KB script | Reads 3 GB dataset in chunks of 50k rows; outputs cleaned parquets. |
| **Data** | `data/accidents_clean.parquet` | 2.77 MB | 200,000 cleaned rows, 12 engineered features. |
| **Data** | `data/nlp_corpus.parquet` | 289.9 KB | 19,609 labelled accident text reports. |
| **Data** | [`data/generate_speed_sequences.py`](data/generate_speed_sequences.py) | 2.5 KB script | Simulates Delhi speed rush hours and friction dips. |
| **Data** | `data/speed_sequences.npz` | 374.9 KB | 49,920 sliding sequence windows (5-lookback, 3-horizon). |
| **Data** | `data/delhi_osm_graph.graphml` | 6.36 MB | Real OpenStreetMap network of Central Delhi (6,792 nodes, 16,650 edges). |
| **ML** | [`ml/train_random_forest.py`](ml/train_random_forest.py) | 2.2 KB | Trains Model 1 on 200k rows (Accuracy: 65%, ROC-AUC: 0.713). |
| **ML** | `ml/models/random_forest_incident_v1.pkl` | 9.04 MB | Serialized scikit-learn Random Forest ensemble. |
| **ML** | [`ml/train_xgboost.py`](ml/train_xgboost.py) | 2.3 KB | Trains Model 2 on 4 severity classes (Accuracy: 64.6%). |
| **ML** | `ml/models/xgboost_severity_v1.pkl` | 546.8 KB | Serialized XGBoost multiclass model. |
| **ML** | [`ml/train_lstm.py`](ml/train_lstm.py) | 3.4 KB | Trains PyTorch 2-layer LSTM for 12 epochs (MAE: 3.66 km/h). |
| **ML** | `ml/models/lstm_traffic_v1.pt` | 125.7 KB | PyTorch weights tensor dictionary for speed forecasting. |
| **ML** | [`ml/train_nlp.py`](ml/train_nlp.py) | 2.1 KB | Trains TF-IDF vectorizer + Logistic Regression. |
| **ML** | `ml/models/nlp_classifier_v1.pkl` | 183.4 KB | Serialized pipeline (TF-IDF + classifier). |
| **Backend** | [`backend/main.py`](backend/main.py) | 2.9 KB | FastAPI app entrypoint, CORS, startup lifespan, `/ws/telemetry`. |
| **Backend** | [`backend/ml_inference.py`](backend/ml_inference.py) | 5.5 KB | Loads all 4 models once in memory; thread-safe inference methods. |
| **Backend** | [`backend/graph_router.py`](backend/graph_router.py) | 8.8 KB | Dynamic Dijkstra with speed/weather friction edge penalties. |
| **Backend** | [`backend/kafka_consumer.py`](backend/kafka_consumer.py) | 14.8 KB | 2.5-second async loop, kinematics stepper, telemetry generator. |
| **Backend** | [`backend/websocket_manager.py`](backend/websocket_manager.py) | 1.3 KB | Connection pool manager; dead socket cleanup. |
| **Backend** | `backend/routers/incidents.py`, `dispatch.py`, `metrics.py` | ~2.5 KB total | REST endpoints for UI actions and monitoring. |
| **Frontend** | [`src/services/apiService.js`](src/services/apiService.js) | 2.1 KB | Axios REST client with fallback tolerance. |
| **Frontend** | [`src/hooks/useWebSocket.js`](src/hooks/useWebSocket.js) | 2.3 KB | Auto-reconnecting WebSocket client with state dispatch. |
| **Frontend** | [`src/App.jsx`](src/App.jsx) | 7.8 KB | Connected to real WebSocket stream; triggers real Dijkstra dispatch. |
| **Frontend** | [`src/components/Header.jsx`](src/components/Header.jsx) | 9.0 KB | Shows live backend status badge (`🟢 BACKEND: LIVE`). |
| **Frontend** | [`src/components/CityOperationsMap.jsx`](src/components/CityOperationsMap.jsx) | 17.0 KB | Renders live incidents, ML metadata popups, and Dijkstra polylines. |
| **Config** | [`vite.config.js`](vite.config.js) | 428 B | Proxies `/api` and `/ws` to FastAPI on port 8000. |

---

## 2. HOW THE SYSTEM ACTUALLY WORKS (THE 2.5-SECOND HEARTBEAT ENGINE)

The system does not sleep or wait for a user to click a button. From the moment FastAPI boots, an asynchronous background task (`backend/kafka_consumer.py`) enters a continuous infinite loop:

```python
# In backend/kafka_consumer.py
while self.is_running:
    # 1. Update ambulance coordinates along Dijkstra paths
    # 2. Check telemetry & run real ML models
    # 3. Broadcast snapshot to React over WebSockets
    await asyncio.sleep(2.5)  # The 2.5-second heartbeat
```

### Why 2.5 Seconds?
- **Network Efficiency:** Sending 60 updates/sec would overwhelm the browser's DOM rendering with React state updates.
- **Perception:** 2.5 seconds feels continuous and fast to a human observer watching cars move on a map.
- **Inference Budget:** Running 4 ML models takes ~10–15 ms, so 2.5 seconds leaves 99% of CPU time completely free.

### Step-by-Step Breakdown of Every 2.5-Second Tick:

```mermaid
sequenceDiagram
    autonumber
    participant Loop as kafka_consumer.py (Heartbeat)
    participant ML as ml_inference.py (4 Models)
    participant Router as graph_router.py (Dijkstra)
    participant WS as websocket_manager.py
    participant React as React 19 Frontend (Browser)

    Loop->>Loop: Tick starts (Record perf_counter)
    Loop->>Loop: Advance dispatched ambulances (route_idx += 1)
    
    alt Every 5th Tick (Every 12.5s)
        Loop->>ML: Pass 12 sensor features to Model 1 (Random Forest)
        ML-->>Loop: rf_confidence %, is_incident (True/False)
        Loop->>ML: Pass 5 historical speeds to Model 3 (PyTorch LSTM)
        ML-->>Loop: predicted_speed_15m (e.g. 21.4 km/h)
        
        opt If is_incident == True
            Loop->>ML: Pass features to Model 2 (XGBoost)
            ML-->>Loop: severity_level (1-4), severity_label
            Loop->>ML: Pass report text to Model 4 (TF-IDF NLP)
            ML-->>Loop: is_emergency (True/False)
            Loop->>Loop: Create new incident at Delhi corridor coordinates
            Loop->>Loop: Prepend incident to active list (max 15)
            Loop->>Loop: Prepend log to events_log (max 50)
        end
    end

    Loop->>Loop: Calculate latency_ms & update throughput metrics
    Loop->>WS: broadcast(TELEMETRY_SNAPSHOT)
    WS->>React: Send JSON via persistent WebSocket
    React->>React: Update map markers, polylines, and event logs
```

---

## 3. THE 4-MODEL INFERENCE PIPELINE (STEP-BY-STEP DATA FLOW)

When an anomaly occurs in the city, the system executes a multi-stage funnel:

### Stage 1: Feature Vector Assembly
Every 12.5 seconds (5 ticks), the engine packages 12 environmental features mimicking urban roadside sensors:
```python
features = {
    'Temperature(F)': 78.5,       # From roadside thermometer / weather station
    'Humidity(%)': 84.0,          # From hygrometer
    'Visibility(mi)': 1.8,        # From optical visibility sensor / airport METAR
    'Wind_Speed(mph)': 9.2,       # From anemometer
    'Precipitation(in)': 0.35,     # From rain gauge
    'Traffic_Signal': 1,          # Road infrastructure attribute
    'Junction': 0,                # Road infrastructure attribute
    'Crossing': 1,                # Road infrastructure attribute
    'Is_Day': 1,                  # Calculated from current clock hour
    'Hour': 19,                   # Current hour (0-23)
    'DayOfWeek': 3,               # 0 = Monday, 6 = Sunday
    'Month': 9                    # 1 to 12
}
```

### Stage 2: Gatekeeper — Model 1 (Random Forest)
- **Role:** Binary filter (`0 = Normal city traffic`, `1 = Genuine incident`).
- **How it runs:**
  ```python
  df = pd.DataFrame([features])
  prob = self.rf_model.predict_proba(df)[0][1]
  is_incident = prob >= 0.50
  ```
- **Why this model?** Random Forest uses 60 decision trees trained on 200,000 real US accident cases. It handles non-linear interactions between heavy rain, visibility drops, and junction crossings without overfitting.
- **If `is_incident == False`:** The reading is discarded as normal background fluctuation. No false alarms sent to dispatchers.

### Stage 3: Speed Lookahead — Model 3 (PyTorch LSTM)
- **Role:** Forecasts road speed 15 minutes into the future ($t+3$).
- **How it runs:**
  ```python
  # Takes last 5 readings: [48 km/h, 42 km/h, 31 km/h, 22 km/h, 15 km/h]
  seq_norm = (np.array(history_speeds) - 5.0) / (90.0 - 5.0)  # MinMax normalize
  x_tensor = torch.tensor(seq_norm, dtype=torch.float32).unsqueeze(0).unsqueeze(-1)
  with torch.no_grad():
      pred_norm = self.lstm_model(x_tensor).squeeze().item()
  pred_speed_kmh = pred_norm * (90.0 - 5.0) + 5.0
  ```
- **Why this model?** LSTMs maintain hidden cell state vectors across timesteps, allowing them to capture deceleration momentum that simple linear regressions miss.

### Stage 4: Urgency Classification — Model 2 (XGBoost)
- **Role:** If Model 1 confirmed an incident, Model 2 determines resource allocation level.
- **Output:**
  - `Level 1` (Minor): Fender bender, no ambulance needed.
  - `Level 2` (Moderate): Traffic block, patrol car required.
  - `Level 3` (Severe): Injuries reported, dispatch nearest ambulance.
  - `Level 4` (Critical): Multi-vehicle pileup, trigger immediate green corridor.

### Stage 5: Unstructured Text Verification — Model 4 (NLP)
- **Role:** Validates citizen messages and emergency calls against TF-IDF n-grams (`"pileup"`, `"heavy smoke"`, `"overturned"`).

---

## 4. DIJKSTRA DYNAMIC ROUTING ON DELHI'S OSM ROAD GRAPH

When an ambulance is dispatched, the system does not draw a straight line. It navigates Delhi's real streets.

### The Road Network Graph
- **File:** `data/delhi_osm_graph.graphml`
- **Source:** OpenStreetMap via OSMnx.
- **Stats:** **6,792 nodes (intersections), 16,650 edges (road segments)** covering Central and South Delhi (Connaught Place, Barakhamba, India Gate, Lodhi Road, Ring Road, AIIMS Trauma Centre).

### Dynamic Edge Cost Weighting Formula
Standard navigation systems calculate the shortest distance. CityPulse calculates the fastest emergency path considering real-time congestion and rain:

$$\text{Weight}(e) = \left(\frac{\text{Length}_m}{\text{Speed}_{m/s}}\right) \times \text{FrictionFactor} \times \text{IncidentPenalty}$$

Where:
1. $\text{Speed}_{m/s} = \min(\text{BaseSpeed}_{\text{road}}, \text{LSTM\_Predicted\_Speed}) \times \frac{1000}{3600}$
2. $\text{FrictionFactor} = 1.0 + (\text{Rain}_{\text{mm}} \times 0.05)$ (wet roads require slower cornering).
3. $\text{IncidentPenalty} = 3.5$ if the edge is within 300 meters of an active accident.

### Path Execution:
```python
# In backend/graph_router.py
start_node = self._find_nearest_node(orig_lat, orig_lng)
target_node = self._find_nearest_node(dest_lat, dest_lng)

# Dijkstra's algorithm finds minimum total weight path
path_nodes = nx.shortest_path(self.graph, source=start_node, target=target_node, weight='weight')

# Converts node IDs back into an array of 77 [lat, lng] coordinates
polyline = [[data['y'], data['x']] for node in path_nodes]
```

When an ambulance travels:
- On tick $t$: Ambulance is at `route_coords[0]`.
- On tick $t+1$ (2.5s later): Index increments to `route_coords[1]`.
- The frontend smoothly moves the ambulance icon along Delhi's actual road curvature!

---

## 5. FRONTEND LIVE SYNCHRONIZATION VIA WEBSOCKETS

### The Client Hook (`src/hooks/useWebSocket.js`)
Instead of polling with `setInterval` (which wastes HTTP handshake bandwidth), the browser opens a single persistent TCP socket:

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/telemetry');

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.type === 'TELEMETRY_SNAPSHOT') {
        // Automatically triggers React state update
        setIncidents(data.incidents);
        setAmbulances(data.ambulances);
        setEvents(data.events);
        setStreamMetrics(data.metrics);
    }
};
```

### Auto-Reconnection & Graceful Fallback
If the Python backend restarts, `useWebSocket.js` catches the `onclose` event and retries with exponential backoff (1s, 2s, 4s). Meanwhile, [`src/App.jsx`](src/App.jsx) switches the header badge to `🟡 MOCK FALLBACK` and activates `mockEngine.js` so the screen never crashes or freezes during a live presentation.

---

## 6. NEXT STEPS — WHY THEY ARE NEEDED & HOW TO CODE THEM

Here is the conceptual breakdown of what to build next, why it matters, and how you can implement it.

---

### Task 1: Real Weather API Integration (Quick Win, ~2 Hours)

#### Why is it needed?
Right now, `kafka_consumer.py` generates temperatures between 70°F and 88°F using `random.uniform()`. While fine for testing, connecting a live weather API means your system reacts to **actual Delhi monsoon rain, winter smog, or heatwaves in real-time**.

#### How it works:
1. Sign up for a free API key at [OpenWeatherMap](https://openweathermap.org/api).
2. The endpoint returns current atmospheric data:
   `https://api.openweathermap.org/data/2.5/weather?lat=28.6139&lon=77.2090&appid={KEY}&units=imperial`
3. Sample JSON response:
   ```json
   {
     "main": { "temp": 82.4, "humidity": 76 },
     "visibility": 4000,
     "wind": { "speed": 8.1 },
     "rain": { "1h": 0.45 }
   }
   ```
4. In `backend/kafka_consumer.py`, add a background helper that fetches this once every 10 minutes and injects the live values into `features` for Random Forest and XGBoost.

---

### Task 2: Interactive Dispatch UI (1–2 Days)

#### Why is it needed?
Currently, the "AMB-3 DISPATCHED" button sends `AMB-03` to a fixed latitude/longitude. A dispatcher should be able to click **any** active incident marker on the map and choose which ambulance to send.

#### How it works:
1. In `src/components/CityOperationsMap.jsx`, add an `onSelect` callback to incident markers:
   ```jsx
   <Marker 
     position={[inc.lat, inc.lng]} 
     eventHandlers={{ click: () => onSelectIncident(inc) }}
   />
   ```
2. When clicked, open a dispatch modal showing:
   - Incident severity & description.
   - List of 5 ambulances sorted by Euclidean distance from the incident.
   - A `"Dispatch Closest Ambulance"` button.
3. The button calls `apiService.dispatchAmbulance(ambulance.id, incident.id, incident.lat, incident.lng)`.
4. FastAPI computes the Dijkstra route, and the user watches the chosen ambulance navigate to the incident in real-time.

---

### Task 3: SMOTE Class Rebalancing for XGBoost (1–2 Days)

#### Why is it needed?
In the US Accidents dataset, accidents are classified from Severity 1 to 4. However:
- `Severity 2`: ~70% of data
- `Severity 3`: ~28% of data
- `Severity 1`: <0.5% of data
- `Severity 4`: <1.5% of data

Because Severity 1 and 4 are so rare, XGBoost tends to ignore them and classify almost everything as Severity 2 or 3.

#### How SMOTE works:
**SMOTE (Synthetic Minority Over-sampling Technique)** does not just duplicate rare rows (which causes overfitting). Instead, it draws a line between two real minority samples in 12-dimensional feature space and creates new synthetic points along that line.

#### How to implement it in `ml/train_xgboost.py`:
```bash
pip install imbalanced-learn
```
```python
from imblearn.over_sampling import SMOTE

# After train_test_split:
print("Before SMOTE class distribution:", Counter(y_train))

smote = SMOTE(random_state=42)
X_train_resampled, y_train_resampled = smote.fit_resample(X_train, y_train)

print("After SMOTE class distribution:", Counter(y_train_resampled))
# Now all 4 classes have equal representation during tree training!
```

---

### Task 4: Persistent SQLite Storage (1 Day)

#### Why is it needed?
If you restart Uvicorn, all active incidents reset to the seed incident. Adding a single-file SQLite database ensures all detected incidents, dispatches, and resolution timestamps persist to disk.

#### How to implement it:
1. Create `backend/database.py` with Python's built-in `sqlite3`:
   ```python
   import sqlite3
   
   def init_db():
       conn = sqlite3.connect("data/citypulse.db")
       cursor = conn.cursor()
       cursor.execute("""
           CREATE TABLE IF NOT EXISTS incidents (
               id TEXT PRIMARY KEY,
               type TEXT,
               severity_label TEXT,
               lat REAL,
               lng REAL,
               road TEXT,
               rf_confidence REAL,
               created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
           )
       """)
       conn.commit()
       conn.close()
   ```
2. Whenever `kafka_consumer.py` generates an incident, call `INSERT INTO incidents ...`.
3. Add a new route `GET /api/incidents/history` to view past logs.

---

## 🎯 SUMMARY OF SYSTEM COMMANDS

To keep both servers running:

```powershell
# Terminal 1: Backend
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Terminal 2: Frontend
npm run dev
```

Inspect live API status directly from your shell:
```powershell
python -c "import requests; print(requests.get('http://127.0.0.1:8000/api/health').json())"
```
