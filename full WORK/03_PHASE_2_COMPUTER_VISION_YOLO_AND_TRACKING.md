# Phase 2 - CCTV Video and YOLO

## What YOLO does

YOLO looks at one image frame and draws boxes around objects it recognises. In this project it recognises cars, buses, trucks, and motorcycles in recorded CCTV videos.

## What YOLO does not do

YOLO does not automatically know that a crash happened. Two boxes can overlap because of camera angle, traffic, or an object being partly hidden.

## What exists now

`cctv/yolo_accident_analyzer.py` opens recorded MP4 files, runs YOLOv8 Nano, counts vehicle boxes, applies a box-overlap heuristic, and saves an annotated frame at `public/cctv_live_frame.jpg`.

The backend uses the frame for the CCTV preview. It does not yet use the frame result to create incidents.

## Important words

- **Frame:** one image from a video.
- **Bounding box:** the rectangle around a detected object.
- **Confidence:** how sure the model is about an object label.
- **Tracking:** matching the same vehicle across consecutive frames.
- **IoU:** a number describing how much two boxes overlap.

## Do next

Choose two accident and two normal videos. Run the detector, save results, and manually record when the heuristic is right or wrong. Do not claim accident detection until you have this evaluation.

Next: `04_PHASE_3_ACCIDENT_DETECTION_AND_TEMPORAL_MODELS.md`.
