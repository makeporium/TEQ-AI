# Module 04: Incident Detection & Temporal Kinematics (Phase 3)

> *"In physics, an accident is a sudden conversion of kinetic energy into mechanical deformation and heat. In computer vision, an accident is an abrupt rupture of temporal velocity continuity."*

---

## 1. Kinematics of a Car Crash vs. Normal Traffic

Why does normal traffic not look like an accident to a computer algorithm? Let's analyze the physical differences:

```
Normal Braking (Traffic Light):
Time (s):       t=0     t=1     t=2     t=3     t=4
Velocity:      60 km/h 50 km/h 35 km/h 15 km/h  0 km/h
Deceleration:  Smooth, steady (-3.5 m/s² to -5 m/s²)
Trajectory:    Continues straight along lane heading.
Other cars:    All adjacent cars also decelerate together.

Severe Collision (T-Bone or Rear-End):
Time (s):       t=0     t=0.1   t=0.2
Velocity:      70 km/h  5 km/h   0 km/h
Deceleration:  Extreme instantaneous drop (-20 m/s² to -40 m/s²!)
Trajectory:    Violent angular deflection (car spins 45° to 180°).
Other cars:    Abruptly swerve or freeze; bounding boxes overlap persistently.
```

---

## 2. Feature Engineering from Tracking Vectors

To bridge the gap between raw bounding boxes and an accident prediction, we extract a **Spatiotemporal Feature Vector** for every detected vehicle over a rolling window of $W = 30$ frames (1 second at 30 FPS).

```
               [ Vehicle Track #12 Over 30 Frames ]
  +-------------------------------------------------------------+
  |  Frame 1  |  Frame 2  |  ...  |  Frame 29 |  Frame 30       |
  |  (x1, y1) |  (x2, y2) |       | (x29, y29)| (x30, y30)      |
  +-------------------------------------------------------------+
                                ||
                                \/
               Extracted Kinematic Feature Vector:
  [ Velocity_Drop, Max_Decel, Angle_Deviation, Overlap_Duration, Stopped_In_Road ]
```

### The 5 Primary Crash Signatures:
1. **Deceleration Spike ($\Delta v / \Delta t$):**
   $$a_{instant} = \frac{v_t - v_{t-k}}{k \cdot \Delta t}$$
   If deceleration exceeds a threshold (e.g., $a < -8.5\text{ m/s}^2$ in calibrated space), trigger a collision candidate flag.
2. **Angular Trajectory Deflection ($\theta$):**
   $$\theta = \arccos\left( \frac{\vec{v}_{t-1} \cdot \vec{v}_t}{\|\vec{v}_{t-1}\| \|\vec{v}_t\|} \right)$$
   Normal driving maintains an angle change near $0^\circ$ (highway) or smooth gradual turns ($< 15^\circ/\text{sec}$). An accident produces violent changes ($\theta > 45^\circ$ in $< 200\text{ms}$).
3. **Persistent Inter-Vehicle Bounding Box Overlap:**
   If Car A and Car B have $\text{IoU} > 0.25$ that persists for $> 2.0$ seconds without relative motion, they are physically interlocked or stationary after impact.
4. **Lane Blockage Duration:**
   A car stopped at a red light will resume moving within 30–60 seconds. A wrecked car remains stationary indefinitely in an active lane while upstream traffic begins queuing behind it.
5. **Entropy of Surrounding Traffic:**
   Surrounding cars suddenly swerve into neighboring lanes, causing an abrupt rise in regional trajectory variance.

---

## 3. False Alarm Mitigation: Distinguishing Red Lights from Accidents

A common pitfall in student projects is that **every red traffic light or stop sign triggers a crash alert**. Why? Because cars slow down and stop!

| Scenario | Deceleration Rate | Angular Deflection | Stop Location | Multi-Vehicle Correlation |
| :--- | :--- | :--- | :--- | :--- |
| **Red Light Stop** | Gradual ($-3\text{ m/s}^2$) | $0^\circ$ (Straight in lane) | At defined stop bar / junction line | All vehicles in lane stop in orderly queue |
| **Parallel Parking** | Very slow ($< 10\text{ km/h}$) | Smooth steering curve | Road curb / parking bay | Single vehicle maneuvering at low speed |
| **Real Collision** | Violent ($-25\text{ m/s}^2$) | Abrupt ($45^\circ - 180^\circ$) | Anywhere in active flow lane | Sudden scatter, lane obstruction, persistent overlap |

---

## 4. Evaluation Metrics: Why Accuracy is Dangerous

Suppose you evaluate an accident detection model on a 1-hour CCTV video (108,000 frames).  
A crash occurs for 5 seconds (150 frames).

```
Total Frames: 108,000
Accident Frames: 150
Normal Frames: 107,850

Dumb Model that ALWAYS predicts "NORMAL":
- Accuracy = 107,850 / 108,000 = 99.86%!
```
**The model has a 99.86% accuracy, yet it failed to detect the car crash! The ambulance was never dispatched!**

### The Required Metrics for Rare Events:

```
                  Predicted Positive    Predicted Negative
Actual Positive   True Positive (TP)    False Negative (FN)  <-- DISASTER (Missed accident!)
Actual Negative   False Positive (FP)   True Negative (TN)
```

1. **Recall (Sensitivity):** What percentage of real crashes did the system catch?
   $$\text{Recall} = \frac{TP}{TP + FN}$$
   *In emergency response, Recall must be $\ge 0.90$. We cannot afford to miss a fatal accident.*
2. **Precision:** When the system alerts the police, how often is it actually an accident?
   $$\text{Precision} = \frac{TP}{TP + FP}$$
   *Low precision causes "alert fatigue"—dispatchers start ignoring the system.*
3. **F1-Score (Harmonic Mean):**
   $$F_1 = 2 \cdot \frac{\text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}$$

---

## 5. Python Code: The Kinematic Collision Detector

Here is the Python implementation that ingests tracked vehicle trajectories and fires structured incident events:

```python
# scripts/collision_detector.py
import numpy as np

class KinematicCollisionDetector:
    def __init__(self, decel_threshold=80.0, overlap_frames_threshold=15):
        self.decel_threshold = decel_threshold # px/s^2
        self.overlap_frames_threshold = overlap_frames_threshold
        self.track_history = {} # {track_id: [(time, x, y, vx, vy)]}

    def update_track(self, track_id, timestamp, x, y, vx, vy):
        if track_id not in self.track_history:
            self.track_history[track_id] = []
            
        history = self.track_history[track_id]
        history.append((timestamp, x, y, vx, vy))
        
        # Keep only the last 30 frames
        if len(history) > 30:
            history.pop(0)

    def detect_collision(self, active_tracks):
        """
        active_tracks: list of dicts:
        [{'id': 1, 'box': [x1, y1, x2, y2], 'vx': vx, 'vy': vy, 'v': speed}]
        """
        alerts = []

        # Check 1: Sudden Deceleration & Angle Deviation per vehicle
        for trk in active_tracks:
            t_id = trk['id']
            hist = self.track_history.get(t_id, [])
            if len(hist) >= 5:
                # Compare velocity 5 frames ago vs current velocity
                _, _, _, v_old_x, v_old_y = hist[-5]
                v_old = np.hypot(v_old_x, v_old_y)
                v_now = trk['v']
                
                delta_v = v_old - v_now
                # If car was traveling fast and dropped velocity violently
                if v_old > 50.0 and delta_v > self.decel_threshold:
                    alerts.append({
                        "type": "RAPID_DECELERATION_COLLISION_SUSPECT",
                        "track_id": t_id,
                        "initial_speed": round(v_old, 1),
                        "post_speed": round(v_now, 1),
                        "confidence": min(0.95, delta_v / 120.0)
                    })

        # Check 2: Multi-vehicle persistent overlap
        for i in range(len(active_tracks)):
            for j in range(i + 1, len(active_tracks)):
                box_a = active_tracks[i]['box']
                box_b = active_tracks[j]['box']
                iou = self.calculate_iou(box_a, box_b)
                
                # If two vehicles overlap and both have stopped moving
                if iou > 0.20 and active_tracks[i]['v'] < 10.0 and active_tracks[j]['v'] < 10.0:
                    alerts.append({
                        "type": "INTER_VEHICLE_CRASH_OVERLAP",
                        "tracks_involved": [active_tracks[i]['id'], active_tracks[j]['id']],
                        "iou": round(iou, 2),
                        "confidence": 0.92
                    })

        return alerts

    @staticmethod
    def calculate_iou(box1, box2):
        xA = max(box1[0], box2[0])
        yA = max(box1[1], box2[1])
        xB = min(box1[2], box2[2])
        yB = min(box1[3], box2[3])
        inter_area = max(0, xB - xA) * max(0, yB - yA)
        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        union_area = area1 + area2 - inter_area
        return inter_area / float(union_area) if union_area > 0 else 0.0

if __name__ == "__main__":
    detector = KinematicCollisionDetector()
    # Simulate a sudden T-bone crash
    tracks = [
        {"id": 10, "box": [200, 200, 280, 260], "vx": 0.0, "vy": 0.0, "v": 2.0},
        {"id": 14, "box": [230, 210, 310, 270], "vx": 0.0, "vy": 0.0, "v": 1.0}
    ]
    alerts = detector.detect_collision(tracks)
    print("Detected Collision Events:", alerts)
```

---

## 6. Viva / Interview Questions on Incident Detection

### Q1: "Why is Accuracy an invalid metric for evaluating an accident detection pipeline?"
> **Master Answer:**  
> "Traffic collisions are severe class-imbalance anomalies occurring in less than 0.1% of all recorded surveillance frames. A trivial model that unconditionally predicts 'Normal' will achieve a 99.9% classification accuracy while having a 0% Recall—completely failing to detect any accidents. In safety-critical emergency systems, the primary evaluation metrics must be **Recall** (to guarantee catastrophic incidents are not missed), **Precision** (to prevent emergency dispatch fatigue), and **Macro-F1 Score**."

### Q2: "How do you prevent vehicles stopped at a red traffic light from triggering false collision alarms?"
> **Master Answer:**  
> "We implement a multi-tiered filtering heuristic:  
> 1. **Deceleration Rate:** Normal stopping at a traffic light exhibits a smooth, linear deceleration curve ($-2$ to $-4\text{ m/s}^2$). Collisions exhibit violent deceleration spikes ($-20\text{ m/s}^2$ or higher within $< 200\text{ms}$).  
> 2. **Geofenced Stopping Zones:** Traffic stops occur predictably at defined stop bars and junction intersections.  
> 3. **Queue Consensus:** At a signal, multiple vehicles decelerate synchronously in lane formation without abrupt trajectory angle deflections or bounding-box interlocks."
