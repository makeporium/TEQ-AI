"""
Model 1 Training: Random Forest Classifier for Incident Detection
Binary Classification:
- Class 1: Major Incident (Severity >= 3)
- Class 0: Routine / Noise (Severity < 3)
Outputs: ml/models/random_forest_incident_v1.pkl
"""

import os
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score, accuracy_score

print("[*] Training Model 1: Random Forest (Incident Detection)...")

PARQUET_PATH = "data/accidents_clean.parquet"
MODEL_OUTPUT = "ml/models/random_forest_incident_v1.pkl"

df = pd.read_parquet(PARQUET_PATH)

feature_cols = [
    'Temperature(F)', 'Humidity(%)', 'Visibility(mi)', 'Wind_Speed(mph)',
    'Precipitation(in)', 'Traffic_Signal', 'Junction', 'Crossing', 'Is_Day',
    'Hour', 'DayOfWeek', 'Month'
]

X = df[feature_cols]
# Binary target: 1 if Severity >= 3, else 0
y = (df['Severity'] >= 3).astype(int)

print(f"[*] Total samples: {len(X):,}")
print(f"[*] Class breakdown: Incident={y.sum():,} ({y.mean()*100:.1f}%), Normal={(1-y).sum():,} ({(1-y.mean())*100:.1f}%)")

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# Laptop-friendly hyper-parameters: n_estimators=100, max_depth=14
rf = RandomForestClassifier(
    n_estimators=100,
    max_depth=14,
    min_samples_split=10,
    min_samples_leaf=4,
    n_jobs=-1,
    random_state=42
)

print("[*] Fitting Random Forest...")
rf.fit(X_train, y_train)

y_pred = rf.predict(X_test)
y_proba = rf.predict_proba(X_test)[:, 1]

acc = accuracy_score(y_test, y_pred)
auc = roc_auc_score(y_test, y_proba)

print(f"[+] Model 1 Evaluation:")
print(f"    - Accuracy: {acc * 100:.2f}%")
print(f"    - ROC-AUC:  {auc:.4f}")
print("\nClassification Report:\n", classification_report(y_test, y_pred))

# Save model artifact and metadata
metadata = {
    'model_name': 'RandomForest_IncidentDetection',
    'feature_names': feature_cols,
    'accuracy': float(acc),
    'roc_auc': float(auc)
}
joblib.dump({'model': rf, 'metadata': metadata}, MODEL_OUTPUT, compress=3)
print(f"[+] Model saved successfully to: {MODEL_OUTPUT} ({os.path.getsize(MODEL_OUTPUT) / (1024*1024):.2f} MB)")
