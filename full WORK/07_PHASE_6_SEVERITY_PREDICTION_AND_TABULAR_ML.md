# Phase 6 - Severity Prediction With Table Data

## The question

Given an accident record and known context such as time, weather, junction, and visibility, can a model estimate a severity category?

## What exists now

- `ml/train_xgboost_smote.py` trains an XGBoost severity model.
- `ml/train_random_forest.py` trains a Random Forest where high severity is treated as class 1.
- `backend/ml_inference.py` loads both saved files and asks them for predictions.

## Important correction

The Random Forest is not a true “incident detector.” Its data contains accidents only. It distinguishes high-severity records from lower-severity records. Rename it or give it real normal/no-incident examples.

## Simple ML words

- **Model:** a pattern learned from examples.
- **Class:** a possible answer, such as low or high severity.
- **Accuracy:** fraction of all correct answers.
- **Recall:** how many true cases of a class were found.
- **Confusion matrix:** a table showing which classes were mistaken for each other.
- **SMOTE:** creates artificial minority examples for training. It does not create new real accidents.

## Do next

Save the exact train/test split, class counts, macro-F1, confusion matrix, and feature list in a results file. Check that no future/outcome information is used as an input.

Next: `08_PHASE_7_ROAD_NETWORKS_OSM_AND_DYNAMIC_DIJKSTRA.md`.
