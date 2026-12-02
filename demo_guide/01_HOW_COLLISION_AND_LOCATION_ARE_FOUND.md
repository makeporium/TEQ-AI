# Step 1: How CityPulse Picks a Location, Plays a Video, and Detects a Collision

When your teacher asks: **"Wait — how do you know *where* the accident happened? Are you picking a random place and playing a random video?"**, this is the exact architecture in [cctv/yolo_accident_analyzer.py](../cctv/yolo_accident_analyzer.py) you should explain cleanly and honestly.

---

## Visual Overview

![Step 1: Video Pool, Place Mapping, and YOLOv8 IoU Math](./images/diagram_1_yolo_iou_and_camera_mapping.png)

---

## 1. Is It Random? Here Is the Exact Mechanism (Cameras vs. Videos)

It is **not** arbitrary GPS coordinates, and it is **not** always the same static video anymore:

### A. The Places Are 6 Fixed Central Delhi Intersections (`DELHI_CAMERAS`)
Defined in `cctv/yolo_accident_analyzer.py` (lines 26–33), all 6 coordinates lie inside the cached OpenStreetMap Central Delhi road network (`data/delhi_osm_graph.graphml`, `6,792` nodes / `16,650` edges):

| Camera ID | Intersection / Corridor Name | Latitude | Longitude |
| :--- | :--- | :--- | :--- |
| `CAM-DEL-IG-01` | India Gate C-Hexagon | `28.6129` | `77.2295` |
| `CAM-DEL-CP-02` | Connaught Outer Circle | `28.6315` | `77.2167` |
| `CAM-DEL-BK-03` | Barakhamba Road | `28.6295` | `77.2285` |
| `CAM-DEL-ITO-04` | ITO Junction | `28.6289` | `77.2400` |
| `CAM-DEL-LD-05` | Lodhi Road Corridor | `28.5890` | `77.2210` |
| `CAM-DEL-CK-06` | Chanakyapuri Corridor | `28.5990` | `77.1950` |

### B. The Videos Are a Shuffled Mixed Replay Pool (`_discover_videos`)
Because we cannot tap into live Delhi Traffic Police CCTV feeds from a university laptop, we simulate multi-camera CCTV feeds using **256 real CCTV `.mp4` videos** stored under `All datasets/CCTV/`:
- `All datasets/CCTV/RoadAccidents/` (`150` clips on disk) -> first **15** sorted `.mp4` files loaded into the active live playlist.
- `All datasets/CCTV/Normal Road/` (`16` clips on disk) -> first **12** sorted `.mp4` files loaded into the active live playlist.
- Total active rotation playlist: **27 clips** (mixed accident + normal traffic), shuffled at startup via `random.shuffle(files)`.
  *(Note: `Testing_Normal_Videos_Anomaly/` also has 90 clips on disk for offline evaluation.)*

### C. How Each Video Gets Mapped to a Place (`_assign_camera_for_video`)
When `_open_next_video()` runs (on startup, when a clip finishes, or automatically every **10 ticks** during continuous live play via `if self._ticks_on_clip > 10:`):
1. It picks a clip from the 27-clip playlist (`random.choice(self.video_files)` avoiding immediate repeat) and seeks into a randomized starting offset (`random.randint(min(20, total_frames//5), max(25, total_frames//2))`) so demos don't get stuck on empty intro frames.
2. It maps that clip to one of the 6 Central Delhi cameras using:
   ```python
   cam = DELHI_CAMERAS[(abs(hash(video_name)) + self.current_video_idx) % len(DELHI_CAMERAS)]
   ```
   That camera (`camera_id`, `road`, `lat`, `lng`) becomes the **active live CCTV node** on the map, updating `self.camera_states[cam_id]`, while the other 5 cameras hold their most recently scanned frame state.

> **How to say this honestly to the teacher:**  
> *"Since live municipal Delhi CCTV streams are restricted, our CCTV ingestion layer emulates a 6-camera Central Delhi intersection network (`DELHI_CAMERAS`) by rotating 27 real surveillance clips—15 accident clips and 12 normal-traffic clips—across those 6 GPS intersections, advancing 12 frames (~0.4s) per loop tick and rotating clips every 10 ticks. So both normal flow and actual crashes organically appear across different Delhi roads."*

---

## 2. How YOLOv8 Detects Vehicles & Flags a Collision (`_analyze_frame`)

Inside `YoloAccidentAnalyzer._analyze_frame()` (`cctv/yolo_accident_analyzer.py`, lines 345–591):

### Step A — Object Detection (`YOLOv8n`)
- Loads pretrained COCO model `yolov8n.pt`.
- Keeps **only 4 road vehicle classes**:
  - `2`: `car`
  - `3`: `motorcycle`
  - `5`: `bus`
  - `7`: `truck`
- Runs:
  ```python
  results = self.model(frame, conf=self.conf_threshold, iou=0.55, agnostic_nms=True, verbose=False)[0]
  ```
  - Default `conf_threshold = 0.25` (adjustable live from **0.05 to 0.95** in Tab 04).
  - **`agnostic_nms=True` is crucial:** Without class-agnostic NMS, YOLOv8 sometimes predicts *both* `car` and `bus` at the exact same bounding box (`IoU = 1.0`), which would trigger a false self-collision! Enabling `agnostic_nms=True` at `iou=0.55` suppresses duplicate multi-class boxes on the same physical vehicle.

For every surviving vehicle `k`, the analyzer extracts:
- Bounding box `[x1, y1, x2, y2]`
- Width `bw = max(1, x2 - x1)`, Height `bh = max(1, y2 - y1)`, Area `area_px = bw * bh`
- Centroid `(cx, cy) = ((x1+x2)//2, (y1+y2)//2)`
- Nearest centroid displacement `displacement_px` vs. the previous frame (`< 85 px` cap).

### Step B — Pairwise Bounding-Box Overlap (IoU) Heuristic
For every distinct vehicle pair `(i, j)` in the frame:

$$\text{Intersection Box: } ix_1 = \max(x_{1A}, x_{1B}),\; iy_1 = \max(y_{1A}, y_{1B}),\; ix_2 = \min(x_{2A}, x_{2B}),\; iy_2 = \min(y_{2A}, y_{2B})$$

$$\text{Area}(A \cap B) = \max(0, ix_2 - ix_1) \times \max(0, iy_2 - iy_1)$$

$$\text{Area}(A \cup B) = \text{Area}(A) + \text{Area}(B) - \text{Area}(A \cap B)$$

$$\text{IoU}(A, B) = \frac{\text{Area}(A \cap B)}{\text{Area}(A \cup B)}$$

### Step C — Exact Vision Anomaly Score, Pre-Warmed Snapshots & Normal-Clip Guard
Starting from `anomaly_score = 0.15` (`collision_detected = False`):
1. **Overlap Collision Rule:** If **any** pair has `iou > self.iou_threshold` (default **`0.12`**, live-tunable from `0.01` to `0.75`):
   - `collision_detected = True`
   - `anomaly_score = max(anomaly_score, 0.88 + min(0.11, iou * 0.1))` *(range `0.880` to `0.990`)*
   - Draws a **red semi-transparent intersection rectangle + red impact circle** labeled `OVERLAP IoU=...` on the frame.
2. **Traffic Density Rule:** If `vehicles_detected > 4`:
   - `anomaly_score = max(anomaly_score, 0.65)` *(flags high congestion risk even without overlap)*.
3. **All 6 Cameras Pre-Warmed (`_prewarm_cameras`):** At startup, all 6 Central Delhi cameras capture one initial annotated frame and store `camera_frames[camera_id]` + full `detections`/`iou_pairs` so clicking **any** camera on the map (`GET /api/cctv/frame?camera_id=...`) shows a real analyzed frame instead of a blank standby screen.
4. **Normal Benchmark Feed Protection:** Oblique `Normal Road` clips often produce 2D highway perspective overlaps (`IoU 0.14–0.46`) without an actual wreck. So `_create_video_candidate()` lets `Normal Road` clips update traffic vehicle density & corridor LSTM queues without raising false `[CRITICAL]` crash alerts in the incident feed (while `RoadAccidents` clips and `🚨 TRIGGER CRASH CLIP` trigger genuine incidents).

---

## 3. Real Worked Example Captured from Our Live Backend

Below is an actual frame and JSON calculation trace captured from `RoadAccidents010_x264.mp4` assigned to `CAM-DEL-IG-01` (**India Gate C-Hexagon**, `28.6129, 77.2295`):

![Live YOLOv8n Annotated Crash Frame (RoadAccidents010_x264.mp4 Frame #29)](./images/live_yolo_crash_frame.jpg)

Look at the real detections in [live_crash_incident_sample.json](./live_crash_incident_sample.json) (`cctv_analysis`, Frame `29 / 528`, resolution `320x240`):
- **4 vehicles detected (`cars = 4`):**
  - `#1 car` (`89.0%` conf): `bbox = [133, 1, 248, 40]` -> `115 × 39 = 4,485 px²`, centroid `[190, 20]`
  - `#2 car` (`85.0%` conf): `bbox = [88, 25, 261, 100]` -> `173 × 75 = 12,975 px²`, centroid `[174, 62]`
  - `#3 car` (`54.7%` conf): `bbox = [254, 6, 309, 45]` -> `2,145 px²`
  - `#4 car` (`51.2%` conf): `bbox = [0, 0, 58, 31]` -> `1,798 px²`
- **Winning Pair (`#1 car vs #2 car`):**
  - Overlap box = `[133, 25, 248, 40]` -> width `248 - 133 = 115 px`, height `40 - 25 = 15 px`
  - `Area(A ∩ B) = 115 × 15 = 1,725 px²`
  - `Area(A ∪ B) = 4,485 + 12,975 - 1,725 = 15,735 px²`
  - `IoU = 1,725 / 15,735 = 0.1096` -> **exceeds threshold `0.08` -> `triggered = true`**
  - `anomaly_score = 0.88 + min(0.11, 0.1096 × 0.1) = 0.891`
  - Notice pair `#2 car vs #3 car` had `IoU = 140 / 14,980 = 0.0093 <= 0.08`, so it stayed `triggered = false`.

> **Academic Honesty Note (Great Viva Point):**  
> IoU bounding-box overlap is an **unsupervised geometric proxy**, not a 3D collision classifier—so in Tab 04 we intentionally expose the `conf` and `IoU` sliders and raw frame toggle so anyone can inspect false positives caused by 2D camera perspective and see why downstream **Spark multi-stream fusion** is required before escalating severity.
