"""
Model 2 Retraining: XGBoost with SMOTE Class Rebalancing
Addresses severe class imbalance in US Accidents dataset:
- Severity 1 (Minor): Originally only 154 cases (~0.07%)
- Severity 2 (Moderate): 117,810 cases (~58.9%)
- Severity 3 (Severe): 81,906 cases (~40.9%)
- Severity 4 (Critical): Originally only 130 cases (~0.06%)

Uses Synthetic Minority Over-sampling Technique (SMOTE) to interpolate
minority decision regions in 12-dimensional feature space.
Outputs: ml/models/xgboost_severity_v2_smote.pkl
"""

import os
import joblib
import pandas as pd
import numpy as np
from collections import Counter
from xgboost import XGBClassifier
from imblearn.over_sampling import SMOTE
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score, f1_score

print("[*] Starting Model 2 Retraining: XGBoost with SMOTE Rebalancing...")

PARQUET_PATH = "data/accidents_clean.parquet"
MODEL_OUTPUT = "ml/models/xgboost_severity_v2_smote.pkl"

df = pd.read_parquet(PARQUET_PATH)

feature_cols = [
    'Temperature(F)', 'Humidity(%)', 'Visibility(mi)', 'Wind_Speed(mph)',
    'Precipitation(in)', 'Traffic_Signal', 'Junction', 'Crossing', 'Is_Day',
    'Hour', 'DayOfWeek', 'Month'
]

X = df[feature_cols]
# Remap 1..4 to 0..3 for XGBoost zero-based class indexing
y = df['Severity'].astype(int) - 1

print("\n--- Original Class Distribution ---")
for cls_idx, count in sorted(Counter(y).items()):
    label = ['Low (1)', 'Moderate (2)', 'High (3)', 'Critical (4)'][cls_idx]
    print(f"  Class {cls_idx} ({label}): {count:,} samples ({count/len(y)*100:.2f}%)")

# Train/Test Stratified Split (80/20)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# Apply SMOTE to training set only (prevent data leakage into test set)
# We balance minority classes (0: Low, 3: Critical) to 15,000 samples each
train_counts = Counter(y_train)
sampling_strategy = {
    0: max(train_counts[0], 12000),   # Severity 1 (Low)
    1: train_counts[1],               # Severity 2 (Moderate)
    2: train_counts[2],               # Severity 3 (High)
    3: max(train_counts[3], 12000)    # Severity 4 (Critical)
}

print(f"\n[*] Applying SMOTE with sampling strategy: {sampling_strategy}...")
smote = SMOTE(sampling_strategy=sampling_strategy, random_state=42, k_neighbors=5)
X_train_resampled, y_train_resampled = smote.fit_resample(X_train, y_train)

print("\n--- Resampled Training Distribution (Post-SMOTE) ---")
for cls_idx, count in sorted(Counter(y_train_resampled).items()):
    label = ['Low (1)', 'Moderate (2)', 'High (3)', 'Critical (4)'][cls_idx]
    print(f"  Class {cls_idx} ({label}): {count:,} samples")

# Train XGBoost with balanced hyper-parameters
xgb = XGBClassifier(
    n_estimators=150,
    max_depth=7,
    learning_rate=0.08,
    subsample=0.85,
    colsample_bytree=0.85,
    objective='multi:softprob',
    num_class=4,
    random_state=42,
    n_jobs=-1,
    eval_metric='mlogloss'
)

print("\n[*] Training XGBoost on SMOTE-balanced feature vectors...")
xgb.fit(X_train_resampled, y_train_resampled)

# Evaluate on UNTOUCHED realistic test set
y_pred = xgb.predict(X_test)
acc = accuracy_score(y_test, y_pred)
macro_f1 = f1_score(y_test, y_pred, average='macro')

print("\n[+] Model Evaluation on Real Test Set:")
print(f"    - Overall Accuracy: {acc * 100:.2f}%")
print(f"    - Macro F1-Score:   {macro_f1 * 100:.2f}%")

target_names = ['Low (1)', 'Moderate (2)', 'High (3)', 'Critical (4)']
classes_present = np.unique(np.concatenate([y_test, y_pred]))
names_present = [target_names[c] for c in classes_present]
print("\nClassification Report:\n", classification_report(y_test, y_pred, target_names=names_present))

# Save enhanced model artifact
metadata = {
    'model_name': 'XGBoost_SeverityClassification_SMOTE_v2',
    'feature_names': feature_cols,
    'class_mapping': {0: 'Low', 1: 'Moderate', 2: 'High', 3: 'Critical'},
    'accuracy': float(acc),
    'macro_f1': float(macro_f1),
    'smote_applied': True
}
os.makedirs("ml/models", exist_ok=True)
joblib.dump({'model': xgb, 'metadata': metadata}, MODEL_OUTPUT, compress=3)
print(f"[+] Saved SMOTE-balanced model to: {MODEL_OUTPUT} ({os.path.getsize(MODEL_OUTPUT) / (1024*1024):.2f} MB)")
