"""
Model 4 Training: NLP Classifier (TF-IDF + Logistic Regression)
Text Incident Classification:
- Ingests citizen incident reports / dispatch texts
- Classifies: 1 (Emergency / Accident Alert) vs 0 (Routine Traffic Chatter)
Outputs: ml/models/nlp_classifier_v1.pkl
"""

import os
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score

print("[*] Training Model 4: NLP Text Classifier (TF-IDF + Logistic Regression)...")

PARQUET_PATH = "data/nlp_corpus.parquet"
MODEL_OUTPUT = "ml/models/nlp_classifier_v1.pkl"

df = pd.read_parquet(PARQUET_PATH)

X_text = df['text']
y = df['label']

print(f"[*] Training on {len(df):,} labeled text reports...")

X_train, X_test, y_train, y_test = train_test_split(
    X_text, y, test_size=0.2, random_state=42, stratify=y
)

vectorizer = TfidfVectorizer(
    max_features=5000,
    ngram_range=(1, 2),
    stop_words='english',
    sublinear_tf=True
)

print("[*] Computing TF-IDF sparse matrices...")
X_train_vec = vectorizer.fit_transform(X_train)
X_test_vec = vectorizer.transform(X_test)

logreg = LogisticRegression(C=2.0, max_iter=300, random_state=42)

print("[*] Fitting Logistic Regression...")
logreg.fit(X_train_vec, y_train)

y_pred = logreg.predict(X_test_vec)
acc = accuracy_score(y_test, y_pred)

print(f"[+] Model 4 Evaluation:")
print(f"    - Accuracy: {acc * 100:.2f}%")
print("\nClassification Report:\n", classification_report(y_test, y_pred, target_names=['Routine (0)', 'Emergency (1)']))

# Save both vectorizer and classifier in one atomic artifact
metadata = {
    'model_name': 'TFIDF_LogReg_TextClassifier',
    'accuracy': float(acc),
    'num_features': len(vectorizer.get_feature_names_out())
}

joblib.dump({
    'vectorizer': vectorizer,
    'model': logreg,
    'metadata': metadata
}, MODEL_OUTPUT, compress=3)

print(f"[+] Saved NLP classifier artifact to: {MODEL_OUTPUT} ({os.path.getsize(MODEL_OUTPUT) / (1024*1024):.2f} MB)")
