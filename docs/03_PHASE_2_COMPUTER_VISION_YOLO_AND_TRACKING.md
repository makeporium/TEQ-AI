# Phase 2 - CCTV Video and YOLO

## What YOLO does

YOLO looks at one image frame and draws boxes around objects it recognises. In this project it recognises cars, buses, trucks, and motorcycles in recorded CCTV videos.

## What YOLO does not do

YOLO does not automatically know that a crash happened. Two boxes can overlap because of camera angle, traffic, or an object being partly hidden.

## What exists now

`cctv/yolo_accident_analyzer.py` opens recorded MP4 files across 27 cataloged clips (`RoadAccidents` and `Normal Road`), runs YOLOv8 Nano with class-agnostic NMS (`agnostic_nms=True`, `iou=0.55`), evaluates pairwise vehicle box IoU overlap, streams raw/annotated frames over `/api/cctv/frame`, and exposes frame stepping and threshold tuning in Tab `04 VIDEO AI & YOLO INSPECTOR`.

When overlap exceeds `iou_threshold`, the telemetry flows into Kafka `cctv-events`, joins in PySpark onto `fused-events`, and creates review-required `Candidate` incidents in FastAPI.

## Important words

- **Frame:** one image from a video.
- **Bounding box:** the rectangle around a detected object.
- **Confidence:** how sure the model is about an object label.
- **Tracking:** matching the same vehicle across consecutive frames.
- **IoU:** a number describing how much two boxes overlap.

## Do next

Choose two accident and two normal videos. Run the detector, save results, and manually record when the heuristic is right or wrong. Do not claim accident detection until you have this evaluation.

Next: `04_PHASE_3_ACCIDENT_DETECTION_AND_TEMPORAL_MODELS.md`.
