# Module 03: Computer Vision, Object Detection & Tracking (Phase 2)

> *"A novice believes that downloading YOLO gives them an accident detector.  
> An engineer knows: YOLO only detects bounding boxes. Turning bounding boxes into physical intelligence requires tracking, kinematics, and coordinate homography."*

---

## 1. Digital Images, Tensors & Convolutional Networks

### A. How Computers "See"
A video is nothing more than a sequence of static images (**frames**) played at 24 to 30 frames per second (FPS).  
An image with a resolution of $1920 \times 1080$ is a 3-dimensional array (**Tensor**) of numbers:
$$\text{Tensor Shape: } [H, W, C] = [1080, 1920, 3]$$
Where:
- $H = 1080$ (Height / rows of pixels)
- $W = 1920$ (Width / columns of pixels)
- $C = 3$ (Color channels: Red, Green, Blue in RGB; or Blue, Green, Red in OpenCV BGR)
- Each pixel value is an 8-bit unsigned integer (`uint8`) from **0 (black)** to **255 (maximum intensity)**.

```
Pixel at (x=150, y=300): [R=214, G=45, B=12]  --> Appears bright orange/red
```

### B. Convolutional Neural Networks (CNNs)
Traditional feedforward networks fail on images because flattening a $1920 \times 1080 \times 3$ image produces **6.2 million input weights per single neuron**.
CNNs solve this with **Convolutions**:
- A small matrix (e.g., $3 \times 3$ kernel/filter) slides across the image.
- Early layers detect edges, lines, and gradients.
- Middle layers combine edges into geometric shapes (tires, windshields, headlights).
- Deep layers assemble shapes into semantic concepts (car, bus, motorcycle, pedestrian).

---

## 2. Object Detection: Two-Stage vs. Single-Stage (YOLO)

```
Two-Stage Detectors (e.g., Faster R-CNN):
[ Image ] ---> [ Region Proposal Network (RPN) ] ---> [ Classify & Refine Boxes ]
Pros: Extremely accurate.
Cons: Slow (5 - 10 FPS). Cannot run real-time on standard CPUs or edge devices.

Single-Stage Detectors (e.g., YOLO - You Only Look Once):
[ Image ] --------------------> [ Unified Deep CNN ] --------------------> [ Class + Box Predictions ]
Pros: Blazingly fast (30 - 100+ FPS). Real-time.
Cons: Historically slightly lower recall on tiny objects (solved in modern YOLOv8/v11).
```

### How YOLO Works Internally (YOLOv8 Architecture)
1. **Backbone (Modified CSPDarknet53):** Downsamples the input image and extracts multi-scale visual features.
2. **Neck (PANet / Path Aggregation Network):** Combines low-level spatial features (sharp object boundaries) with high-level semantic features (object classes).
3. **Head (Anchor-Free Decoupled Head):** Predicts three outputs per grid cell directly:
   - **Bounding Box Coordinates:** Center $x$, Center $y$, Width $w$, Height $h$.
   - **Objectness Score:** Probability that an object exists in this region.
   - **Class Probabilities:** Softmax distribution over classes (`car`, `truck`, `bus`, `motorcycle`).

---

## 3. Critical Detection Metrics: IoU & NMS

### A. Intersection over Union (IoU)
When an algorithm predicts a bounding box ($B_{pred}$) and the ground truth box is ($B_{gt}$), IoU measures how well they overlap:

$$\text{IoU} = \frac{\text{Area of Overlap }(B_{pred} \cap B_{gt})}{\text{Area of Union }(B_{pred} \cup B_{gt})}$$

- **IoU = 1.0:** Perfect overlap.
- **IoU > 0.5:** Standard threshold for a "successful detection".
- **IoU = 0.0:** Complete miss.

### B. Non-Maximum Suppression (NMS)
Because YOLO processes feature maps in parallel, it often predicts 10 overlapping bounding boxes around the exact same red car.  
**NMS eliminates the duplicates:**
1. Sort all predicted boxes by confidence score.
2. Pick the box with the highest confidence.
3. Calculate IoU between this box and all other surrounding boxes.
4. If $\text{IoU} > 0.45$, discard the other boxes as redundant duplicates.
5. Repeat until only unique object boxes remain.

---

## 4. The Detection-to-Tracking Gap: Why Detection is Not Enough

YOLO is **stateless**. It looks at Frame #1, detects 5 cars. Then it looks at Frame #2, detects 5 cars.  
**It has no idea which car in Frame #2 corresponds to which car in Frame #1!**

```
Frame 1: Car detected at [x=100, y=200]
Frame 2: Car detected at [x=115, y=200]
Does YOLO know this is the same car moving at 15 px/frame?
NO! To YOLO, Frame 2 is a brand new image with a brand new car.
```

To measure speed, deceleration, or accidents, you must **Track** objects across time.

### ByteTrack: The State-of-the-Art Multi-Object Tracker
ByteTrack assigns a persistent **Track ID** (e.g., `Car #42`) across consecutive frames using two components:
1. **Kalman Filter:** A mathematical algorithm that estimates the physical state of a moving object (position and velocity) and predicts where it will be in the next frame based on physics.
2. **Hungarian Algorithm (Bipartite Matching):** Matches the Kalman filter's predicted positions with YOLO's actual detections using an IoU distance matrix.

```
Frame 1: Car #42 detected at [100, 200]
Frame 2: Kalman filter predicts Car #42 should be near [114, 200]
         YOLO detects a car at [115, 200]
         Hungarian Algorithm associates them: Both belong to Track ID #42!
```

---

## 5. The Perspective Trap: Pixel Speed vs. Real-World km/h

A car near the camera might move **100 pixels** in 1 second.  
A car far away on the highway horizon moves **5 pixels** in 1 second.  
**Are they traveling at different speeds? NO! Both are driving at 60 km/h.**

Camera lenses cause **perspective foreshortening**. You cannot calculate speed using raw pixel distances:
$$\text{Speed } \neq \frac{\sqrt{\Delta x^2 + \Delta y^2}}{\Delta t} \text{ (This is meaningless pixel drift!)}$$

### Homography Transformation
To obtain real-world speeds, you apply a **Homography Matrix ($H$)** that maps the trapezoidal perspective view into a flat, top-down "bird's eye" view:

$$\begin{bmatrix} X_{real} \\ Y_{real} \\ 1 \end{bmatrix} = \mathbf{H} \begin{bmatrix} x_{pixel} \\ y_{pixel} \\ 1 \end{bmatrix}$$

Once mapped to real-world metric coordinates, distance is measured in meters, giving true vehicle speed in km/h.

---

## 6. Python Code: Real-time Vehicle Detection & Tracking

Here is the complete script using Ultralytics YOLOv8 and ByteTrack to track vehicles and measure frame-by-frame velocity:

```python
# scripts/track_vehicles.py
import cv2
from ultralytics import YOLO
import numpy as np

# Load lightweight nano model (~6 MB, runs at 35+ FPS on CPU)
model = YOLO("yolov8n.pt")

# Target only vehicle classes in COCO: 2=car, 3=motorcycle, 5=bus, 7=truck
VEHICLE_CLASSES = [2, 3, 5, 7]

def process_cctv_feed(video_path):
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    
    # Store previous positions to compute trajectory vectors: {track_id: (last_x, last_y)}
    prev_positions = {}

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            break

        # Run YOLO with ByteTrack enabled
        results = model.track(
            source=frame,
            classes=VEHICLE_CLASSES,
            persist=True,
            tracker="bytetrack.yaml",
            conf=0.35,
            verbose=False
        )

        boxes = results[0].boxes
        if boxes is not None and boxes.id is not None:
            track_ids = boxes.id.int().cpu().tolist()
            xyxy = boxes.xyxy.cpu().tolist()
            classes = boxes.cls.int().cpu().tolist()

            for track_id, box, cls_id in zip(track_ids, xyxy, classes):
                x1, y1, x2, y2 = map(int, box)
                center_x = (x1 + x2) // 2
                center_y = (y1 + y2) // 2

                # Compute pixel velocity vector if seen in previous frame
                velocity = 0.0
                if track_id in prev_positions:
                    px_prev, py_prev = prev_positions[track_id]
                    pixel_dist = np.sqrt((center_x - px_prev)**2 + (center_y - py_prev)**2)
                    velocity = pixel_dist * fps # Pixels per second

                prev_positions[track_id] = (center_x, center_y)

                # Draw bounding box and telemetry
                label = f"ID:{track_id} | V:{int(velocity)}px/s"
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(frame, label, (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

        cv2.imshow("TEQ CCTV Vision Pipeline", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    # Test on one of your road accident videos
    VIDEO_PATH = "All datasets/CCTV/RoadAccidents/RoadAccidents001_x264.mp4"
    process_cctv_feed(VIDEO_PATH)
```

---

## 7. Viva / Interview Questions on Computer Vision & Tracking

### Q1: "Why does pretrained YOLO not detect accidents out of the box?"
> **Master Answer:**  
> "Pretrained YOLO models (such as those trained on the COCO dataset) are trained exclusively on static object localization and classification across 80 discrete visual classes (e.g., person, car, dog). A 'traffic accident' is not a visual object class—it is an **event extended over time**. Bounding box overlap alone does not signify an accident because camera perspective causes occlusions where one car appears in front of another. Detecting an accident requires temporal tracking over consecutive frames to identify anomalous physical dynamics: sudden negative acceleration (deceleration to zero), severe trajectory angle deviations, or prolonged stoppage in an active traffic lane."

### Q2: "What is the difference between Non-Maximum Suppression (NMS) and Intersection over Union (IoU)?"
> **Master Answer:**  
> "IoU is a geometric metric that quantifies the spatial overlap between two bounding boxes by dividing the area of their intersection by the area of their union. NMS is an algorithmic post-processing procedure that uses IoU to eliminate redundant overlapping bounding box predictions for the same object, preserving only the detection with the highest confidence score."

### Q3: "How does ByteTrack maintain object identities through occlusions?"
> **Master Answer:**  
> "Traditional trackers (like SORT) discard low-confidence detections below a rigid threshold (e.g., 0.5), which causes tracking identity switches when a vehicle becomes partially occluded by a truck or tree. ByteTrack introduces a two-stage association strategy: it first matches high-confidence detections with existing tracks using a Kalman filter. Then, instead of discarding low-confidence detections, it attempts a second association step between the remaining tracks and the low-confidence detections. This preserves track continuity through severe occlusions and motion blur."
