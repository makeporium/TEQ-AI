"""
Model 2 Training: XGBoost Classifier for Severity Level Classification
Multiclass Classification:
- Severity 1 -> Class 0 (Low)
- Severity 2 -> Class 1 (Moderate)
- Severity 3 -> Class 2 (High)
- Severity 4 -> Class 3 (Critical)
Outputs: ml/models/xgboost_severity_v1.pkl
"""

import os
import joblib
import pandas as pd
import numpy as np
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score

print("[*] Training Model 2: XGBoost (Severity Classification)...")

PARQUET_PATH = "data/accidents_clean.parquet"
MODEL_OUTPUT = "ml/models/xgboost_severity_v1.pkl"

df = pd.read_parquet(PARQUET_PATH)

feature_cols = [
    'Temperature(F)', 'Humidity(%)', 'Visibility(mi)', 'Wind_Speed(mph)',
    'Precipitation(in)', 'Traffic_Signal', 'Junction', 'Crossing', 'Is_Day',
    'Hour', 'DayOfWeek', 'Month'
]

X = df[feature_cols]
# Remap 1..4 to 0..3 for XGBoost zero-based class indexing
y = df['Severity'].astype(int) - 1

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

xgb = XGBClassifier(
    n_estimators=120,
    max_depth=6,
    learning_rate=0.08,
    subsample=0.8,
    colsample_bytree=0.8,
    objective='multi:softprob',
    num_class=4,
    random_state=42,
    n_jobs=-1,
    eval_metric='mlogloss'
)

print("[*] Fitting XGBoost...")
xgb.fit(X_train, y_train)

y_pred = xgb.predict(X_test)
acc = accuracy_score(y_test, y_pred)

print(f"[+] Model 2 Evaluation:")
print(f"    - Accuracy: {acc * 100:.2f}%")
target_names = ['Low (1)', 'Moderate (2)', 'High (3)', 'Critical (4)']
# Only include classes present in the test set to avoid zero-division warning
classes_present = np.unique(np.concatenate([y_test, y_pred]))
names_present = [target_names[c] for c in classes_present]
print("\nClassification Report:\n", classification_report(y_test, y_pred, target_names=names_present))

# Save model artifact
metadata = {
    'model_name': 'XGBoost_SeverityClassification',
    'feature_names': feature_cols,
    'class_mapping': {0: 'Low', 1: 'Moderate', 2: 'High', 3: 'Critical'},
    'accuracy': float(acc)
}
joblib.dump({'model': xgb, 'metadata': metadata}, MODEL_OUTPUT, compress=3)
print(f"[+] Model saved successfully to: {MODEL_OUTPUT} ({os.path.getsize(MODEL_OUTPUT) / (1024*1024):.2f} MB)")
