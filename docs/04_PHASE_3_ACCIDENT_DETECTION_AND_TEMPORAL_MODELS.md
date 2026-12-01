# Phase 3 - From Vehicle Boxes to Possible Incidents

## The idea

A crash is about change over time, not only one frame. A better rule uses several frames: a vehicle may stop suddenly, turn unexpectedly, overlap persistently, or block a lane.

## Current status

The code only uses box overlap and a vehicle-count rule. It does not have reliable vehicle IDs across frames, calibrated speed, manual accident timestamps, or measured precision/recall.

## Build a simple honest baseline

1. Mark short video windows as accident or normal by hand.
2. Keep whole videos separate between training and testing.
3. Make simple features: vehicle count, stopped time, overlap duration, and motion change.
4. Train a basic classifier.
5. Report precision, recall, F1, and false alarms.

## Why whole-video splitting matters

Frames from the same video look almost identical. If some go to training and some to testing, the score will look excellent even when the model fails on a new video.

## Success criterion

The detector must produce a saved result file and an error analysis, not only a red “collision” label in the UI.

Next: `05_PHASE_4_BACKEND_FASTAPI_AND_WEBSOCKETS.md`.
