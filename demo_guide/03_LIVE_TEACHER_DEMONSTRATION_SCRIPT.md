# Step 3: Word-for-Word Teacher Demonstration Script, Complete Dot Legend & Viva Q&A

Follow this exact **5-minute walkthrough** on `http://localhost:5173/` when presenting to your teacher. Notice every concept maps directly to a live visual element and a clickable calculation inspector.

---

## Visual Overview: Closed-Loop Traffic, Dijkstra Routing & 6 Signals

![Step 3: Closed-Loop Traffic Flow, Dijkstra Dispatch, and 6-Signal Green Wave](./images/diagram_3_dijkstra_and_signals_flow.png)

---

## Pre-Demo Launch Check (10 Seconds)
1. Double-click `START_SYSTEM.bat` (or ensure Kafka KRaft, PySpark, FastAPI, and Vite are running).
2. Open `http://localhost:5173/` (press `Ctrl + Shift + R` once if an older tab was left open).
3. Verify the top header bar reads:
   - **`BACKEND: LIVE (FASTAPI + WS)`**
   - **`Kafka: LIVE · Spark: STREAM (...)`**
   - **`New Delhi | 6,792 OSM NODES · LIVE TRAFFIC v2`**

---

## Complete Meaning of Every Dot Color & Map Symbol (`02 CITY OPERATIONS MAP`)

Point directly to the top-right collapsible **`MAP LEGEND & DOT COLORS`** box and explain each color clearly:

### A. Moving Traffic Car Dots (`120` Live Vehicles Across `10` Citywide OSM Corridors, Canvas-Rendered)
> **Are these cars ONLY around the 6 CCTV cameras? No!**  
> - **CCTV Detection (`YOLOv8`):** Only the **6 camera intersections** (`IG`, `CP`, `BK`, `ITO`, `LD`, `CK`) perform frame-by-frame video bounding-box detection.
> - **Citywide Traffic Simulation (`120` Vehicles Across `10` OSM Corridors):** Traffic flows across the wider `6,792`-node Central & South Delhi road network—including **non-camera arterials** (`Pusa Road / Karol Bagh`, `Mandi House`, `Pragati Maidan`, `Khan Market`, `Moti Bagh`, `RML`, `AIIMS`, `South Extension`). Since cities don't have live private GPS beacons on every civilian car, this **mesoscopic flow stream (`12` cars × `10` corridors)** converts corridor speeds, red-light queues, crash radii, and localized bypass detours (`<= 1.45 km`) into real-time road traffic across the city.

| Dot Color | Vehicle State | Physics & How It Connects to Backend Algorithms |
| :--- | :--- | :--- |
| 🔵 **Blue (`#0284c7`)** | **Free-Flowing Traffic** (`35–50 km/h`) | Drives along real cached Central Delhi OSM road polylines (`COR-CP-IG`, `COR-CP-ITO`, `COR-ITO-LD`, `COR-LD-CK`, `COR-CK-CP`, `COR-IG-AIIMS`). Supplies corridor baseline `current_kmh` into **PyTorch LSTM**. |
| 🟠 **Amber (`#f59e0b`)** | **Stopped / Queuing at RED Signal** (`0 km/h`) | Decelerates and waits within `250m` of any intersection whose cross light is `RED`. Red-light queue count adds drag (`0.08 + 0.025 × queue`) into live corridor speed & **LSTM** inputs. |
| 🔴 **Red (`#dc2626`)** | **Crash Zone Congestion** (`6–18 km/h`) | Vehicles slowing down within `550m` of an active crash site. Drives corridor `speed_drop_pct` into **Kafka `sensor-events` -> PySpark `fused-events` -> Severity escalation** & slows **OSM Dijkstra** edges. |
| 🟢 **Green (`#16a34a`)** | **Diverted Civilian Traffic** | Only corridors passing within `1.45 km` of the crash divert `50%` of their cars onto the green dashed OSM bypass polyline (leaving unrelated Delhi corridors full of normal flow!), cutting incident corridor jam penalty by `28%`. |

### B. Controlled Intersections, Cameras, Incidents & Ambulances
| Symbol | Color / Ring Meaning | Click Action |
| :--- | :--- | :--- |
| **`IG-01 NS 🟢 EW 🔴`** + Road Junction Dot | Offset SE from center (`🟢/🔴` junction fill). **Green border + `⚡ AMB-01`** = `GREEN WAVE PREEMPTION`. **Amber border + `DIVERT`** = `DIVERSION HOLD` holding crash approach RED. **White border** = `ADAPTIVE QUEUE BALANCING`. | Click to see reason + **`Force N/S` / `Force E/W` / `Auto AI`** + **`GOD'S EYE SIGNAL MATH`**. |
| **`📹 CAM-DEL-...`** | Offset NW from center. **Purple** = live active feed, **Red** = collision overlap triggered, **Dark Slate** = pre-warmed cached camera frame. | Click to view live/cached YOLO frame, vehicle count & pairwise IoU math. |
| **🔵★ Blue Star Pin + Blue Halo** | **Selected Target Incident** currently targeted in Panel 03, framed by a translucent blue radius halo. | Click another red dot to switch target, or open **God's Eye Calculation View**. |
| **🔴 Red Dot Pin** | **Active Unselected Incident** (`550m` Dijkstra penalty radius; capped at `6` incidents). | Click to select for dispatch. |
| **🟡 / 🔴 Corridor Heat Circle** | Concentric amber (`medium` `+3–7m` delay) or red (`high` `+8m+` delay) ring predicted 15m ahead by **PyTorch LSTM**. | Click to inspect exact 5-step LSTM speed array & delay equation. |
| **Dashed Slate Line (`---`)** | Monitored **10 OSM Arterial Road Corridors** carrying the 120 live cars. | Click `TRAFFIC CARS` toggle to show/hide. |
| **🚑 Ambulance (`🟩` Patrol / `🟦` Dispatched)** + **Solid Blue Line** | `5` Central Delhi units. Dispatched units plot a **solid Blue polyline** showing shortest OSM Dijkstra path avoiding both crash zones and slow traffic corridors. | Click to inspect live Dijkstra formula & edge penalties. |
| **Dashed Green Line** | `35×` incident-penalty **Computed OSM Diversion Bypass** guiding green diverted car dots around the crash. | Triggered automatically under `AUTO-DISPATCH: ON`, or via **`COMPUTE & PLOT TRAFFIC DIVERSION`**. |
| **Dark `H` Badge (`H AIIMS`, `H RML`)** | Trauma hospitals (`Emergency Bay 3 Reserved` on notification). | Linked in Response Panel. |

---

## Minute-by-Minute Live Demo Script

### Minute 1 — "Real Moving Traffic, 6 Cameras & Automation vs. Human Approval" (`Tab 01`)
1. Stay on **`01 CITY OPERATIONS MAP`**. Point out the **top-left `120 CARS` counter** (`Free / @Red / Jam / Diverted`) flowing across both camera junctions and outer Delhi roads (`Pusa Rd`, `Pragati Maidan`, `Mandi House`, `South Ex`, `Moti Bagh`), plus the **top-right `MAP LEGEND & DOT COLORS`**.
2. Point to **`DEMO & TIME CONTROLS`**: show **`👤 MODE: MANUAL REVIEW`** vs **`🤖 AUTO-DISPATCH: ON`**.
3. Click **`🚨 TRIGGER CRASH CLIP`**.
   - Within ~2 seconds, a red incident pin spawns at one of the 6 Central Delhi cameras, surrounding car dots turn **Red (`Jam`)**, and the incident enters **`03 INCIDENT RESPONSE & DISPATCH`**.

### Minute 2 — "God's Eye Math (Including Intersections & Closed-Loop Traffic)" (`NodeInspectorModal`)
1. Click **`GOD'S EYE MATH ➔`** (or click the Incident pin on the map -> **`GOD'S EYE CALCULATION VIEW ➔`**).
2. Walk the teacher through all **4 Cards** inside the modal:
   - **Card 1 (Severity Calculation):** Model 1 RF %, Model 2 XGBoost SMOTE v2 `[Low, Moderate, High, Critical]` % + Multimodal escalation triggers (`Vision IoU >= 0.88`, `Speed Drop >= 45%`, `Acoustic >= 90 dB`).
   - **Card 2 (Spark Join & Model Inputs):** Kafka partition/offset on `fused-events` + 12 Open-Meteo weather/temporal features.
   - **Card 3 (Dijkstra Unit Ranking):** Ranked ETAs across all 5 ambulances (`AMB-01`..`AMB-05`).
   - **Card 4 (Intersection Signal Controllers & Live Traffic Data Loop):** Live `NS`/`EW` phases and queues for all 6 junctions + interactive **`Force NS` / `Force EW` / `Auto`** overrides, proving how traffic speeds & queues feed **LSTM**, **Kafka/Spark**, and **Dijkstra**!
3. Also click any **Camera badge (`📹 CAM-DEL-ITO-04`, etc.)** to show that **every camera immediately loads its pre-warmed annotated YOLO JPEG frame + pairwise IoU breakdown** (no empty boxes).
4. Close the modal and click **`AUTO-EXECUTE RESPONSE`** (or Dispatch + Divert individually):
   - Watch **Solid Blue Dijkstra Route** plot along OSM streets.
   - Watch upcoming intersections along the route turn **Green Ring (`⚡ AMB-xx GREEN WAVE`)**!
   - Watch the **Dashed Green OSM Bypass** appear and **Green Diverted Car Dots** immediately branch onto the bypass around the crash!
   - Click **`⏩ +5m TIME STEP`** to advance ambulance movement, refresh 5-step LSTM histories, and update corridor signals live.

### Minute 3 — "Tab 03: Dedicated Delhi Signal Preemption & Diversion Network Map"
1. Click tab **`03 INTERSECTION SIGNALS AI`**.
2. Point out the **full Central Delhi OSM map** on the left (with road spines, 36 traffic car dots obeying red/green signals, `550m` crash penalty circles, blue Dijkstra ambulance routes with pulsing green-wave halos, and green bypass route) paired with the **6 Delhi Intersection Controllers deck** on the right.
3. Click **`Force N/S`** or **`Force E/W`** on any intersection card (then **`Auto AI`**) to prove real-time bidirectional control over traffic flow and red-light car queues!

### Minute 4 — "Tab 02: Why 5 Datasets & PySpark 4-Way Feature Fusion"
1. Click tab **`02 KAFKA & SPARK PIPELINE`**.
2. Explain Section 04 (**Multi-Modal Datastreams -> PySpark `fused-events`**): how Kafka carries 5 independent signals (`cctv-events`, `weather-events`, `sensor-events`, `audio-events`, `gps-events`) and Spark inner-joins Streams 1–4 into an 8-feature vector before ML scoring.

### Minute 5 — "Tab 04: Frame-by-Frame YOLOv8 & IoU Inspector (+ Citizen SOS NLP)"
1. Click tab **`04 VIDEO AI & YOLO INSPECTOR`**, pause playback, scrub/step frames, slide **`Detection Conf`** / **`IoU >`**, toggle **`Raw vs YOLO`**, and compare `RoadAccidents` vs `Normal Traffic`.
2. *(Optional)* Click **`REPORT CITIZEN SOS`**, type `"Major head-on pileup near Connaught Place with smoke and trapped people"`, submit, and show **Model 4 TF-IDF + Logistic Regression** immediately escalating to **`Critical`** and auto-dispatching the fastest unit.

---

## Top 8 Teacher Viva Questions & Strong Answers

1. **Q: Are the traffic dots on the map actually connected to your ML models and Dijkstra, or just visual decoration?**  
   **A:** They are **closed-loop**. Backend corridor signals & red-light queues generate live speed drag in `_refresh_corridor_forecasts()`. Those speeds feed directly into **Model 3 (PyTorch LSTM)** 5-step windows, stream through **Kafka `sensor-events` -> PySpark `fused-events`** to trigger **Severity escalation** (`speed_drop >= 45%`), and feed `corridor_zones` (`< 650m`) into **`compute_dijkstra_route()`** so ambulances route around congested traffic intersections—and preempt ahead signals to `GREEN WAVE`.

2. **Q: Why didn't `Normal_Videos_050` flood the incident list even when overhead perspective overlap reached `IoU 0.19–0.46`?**  
   **A:** We empirically benchmarked both folders and verified that elevated highway/parked-car normal clips create persistent 2D perspective bounding-box overlap (`IoU 0.14–0.46`). So `yolo_accident_analyzer.py` sets a balanced `0.12` IoU threshold (preserving sensitivity for real `RoadAccidents` clips and Tab 04 interactive slider experiments), while `_create_video_candidate()` uses `Normal Road` streams strictly for vehicle density/signal-queue estimation rather than false crash dispatch.

3. **Q: Why is Random Forest accuracy ~65% and XGBoost SMOTE v2 ~64.7% instead of 99%?**  
   **A:** Models 1 and 2 intentionally train on `200,000` cleaned **US Accidents** ambient weather, road-feature flags, and time features only—zero future leakage. Weather alone cannot predict crash severity (`ROC-AUC 0.713` is realistic), which is precisely why PySpark fuses XGBoost's atmospheric prior with real-time **YOLO IoU**, **corridor speed drop**, and **acoustic shock**.

4. **Q: Why is Macro-F1 `33.11%` after SMOTE?**  
   **A:** Original classes are heavily imbalanced (`154` Lv.1 and `130` Lv.4 out of `200,000` rows, ~`0.07%` each). Training-only SMOTE (`12,000` minority samples, `k=5`) exposes rare extremes while leaving the test set untouched.

5. **Q: How did you prevent YOLOv8 from detecting a car colliding with itself?**  
   **A:** Enabled class-agnostic NMS (`agnostic_nms=True`, `iou=0.55`) in `YoloAccidentAnalyzer._analyze_frame()`, suppressing duplicate overlapping classes (`car` + `bus` at `IoU=1.0`) on the same physical vehicle.

6. **Q: What happens on empty or unknown words in Citizen SOS NLP?**  
   **A:** `ml_inference.classify_text()` checks `matched_tokens = vec.nnz`; if `0`, it returns `is_emergency = False` (`confidence = 0.0`, `reason = 'no_recognized_vocabulary'`) instead of defaulting to classifier intercept bias.

7. **Q: How does Dijkstra combine traffic, weather, and accidents dynamically?**  
   **A:** Every dispatch recalculates all `16,650` OSM edges:  
   `Weight(edge) = (Length_m / max(min(OSM_speed, Corridor_speed) * 0.27778, 2.0)) * (1 + 0.05 * rain_mm) * IncidentPenalty`  
   Edges `< 650m` from congested corridors slow to live traffic speed, edges `< 550m` from crashes take incident severity penalty, and diversion routes apply a `35×` bypass penalty `< 450m`.

8. **Q: How does Apache Kafka + PySpark run natively on Windows without Docker?**  
   **A:** Kafka 4.1.2 KRaft runs directly via `java.exe -cp tools/kafka/libs/*` in `kafka/run_local_kafka.py` (with automatic `CorruptRecordException` self-recovery), and PySpark 4.3.0 uses our custom `tools/hadoop-win/citypulse-winfs.jar` (`WinLocalFileSystem`) plus pre-flight topic creation in `spark/streaming_feature_join.py`.
