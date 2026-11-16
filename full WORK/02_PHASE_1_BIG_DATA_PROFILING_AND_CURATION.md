# Phase 1 - Understand the Data First

## Why this phase exists

Data is not automatically useful because it is large. We must know what one row or one video means, what the labels mean, and what data is missing.

## Our data in simple words

- **US Accidents CSV:** historical accident records. Good for studying accident severity, not for learning “accident versus normal traffic” because every row is already an accident.
- **NCRB CSV:** Indian city/state totals. Good for charts and project motivation, not for training a real-time model.
- **Road-accident videos:** useful positive examples for visual experiments.
- **Normal-road videos:** useful negative/control examples.

## Important words

- **Feature:** an input used by a model, such as rain or hour of day.
- **Label/target:** the answer a model learns to predict, such as severity.
- **Leakage:** accidentally giving the model information it would not know at prediction time.
- **Train/test split:** keep some data aside to check whether the model really learned.

## What exists now

`data/prepare_us_accidents.py` reads the large CSV in chunks and writes a 200,000-row processed sample. This avoids loading the whole file into laptop memory.

## Do next

Create a data catalogue with source, licence, row/video count, labels, date range, and the exact project question each dataset can answer.

Next: `03_PHASE_2_COMPUTER_VISION_YOLO_AND_TRACKING.md`.
