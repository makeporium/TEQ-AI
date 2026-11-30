"""
ML Inference Engine for TEQ CityPulse
Loads all 4 trained machine learning models into memory at server startup:
- Model 1: Random Forest (Incident Detection)
- Model 2: XGBoost (Severity Classification)
- Model 3: PyTorch LSTM (Traffic Speed Forecasting)
- Model 4: TF-IDF + Logistic Regression (NLP Report Parsing)
"""

import os
import joblib
import torch
import torch.nn as nn
import numpy as np

# Define LSTM architecture matching ml/train_lstm.py
class TrafficLSTM(nn.Module):
    def __init__(self, input_size=1, hidden_size=48, num_layers=2, output_size=1):
        super(TrafficLSTM, self).__init__()
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.lstm = nn.LSTM(input_size, hidden_size, num_layers, batch_first=True, dropout=0.1)
        self.fc = nn.Sequential(
            nn.Linear(hidden_size, 32),
            nn.ReLU(),
            nn.Linear(32, output_size)
        )

    def forward(self, x):
        h0 = torch.zeros(self.num_layers, x.size(0), self.hidden_size)
        c0 = torch.zeros(self.num_layers, x.size(0), self.hidden_size)
        out, _ = self.lstm(x, (h0, c0))
        return self.fc(out[:, -1, :])

class MLInferenceEngine:
    def __init__(self, models_dir="ml/models"):
        self.models_dir = models_dir
        print("[*] Loading ML models into memory...")

        # 1. Random Forest (Incident Detection)
        rf_path = os.path.join(models_dir, "random_forest_incident_v1.pkl")
        rf_pack = joblib.load(rf_path)
        self.rf_model = rf_pack['model']
        self.rf_features = rf_pack['metadata']['feature_names']
        print(f" [+] Model 1 (Random Forest) loaded. Features: {len(self.rf_features)}")

        # 2. XGBoost (Severity Classification - SMOTE Balanced v2)
        xgb_smote_path = os.path.join(models_dir, "xgboost_severity_v2_smote.pkl")
        xgb_path = xgb_smote_path if os.path.exists(xgb_smote_path) else os.path.join(models_dir, "xgboost_severity_v1.pkl")
        xgb_pack = joblib.load(xgb_path)
        self.xgb_model = xgb_pack['model']
        self.class_mapping = xgb_pack['metadata']['class_mapping']
        print(f" [+] Model 2 (XGBoost) loaded from {os.path.basename(xgb_path)}.")

        # 3. PyTorch LSTM (Speed Forecasting)
        lstm_path = os.path.join(models_dir, "lstm_traffic_v1.pt")
        checkpoint = torch.load(lstm_path, map_location=torch.device('cpu'), weights_only=False)
        cfg = checkpoint['model_config']
        self.lstm_model = TrafficLSTM(
            input_size=cfg['input_size'],
            hidden_size=cfg['hidden_size'],
            num_layers=cfg['num_layers'],
            output_size=cfg['output_size']
        )
        self.lstm_model.load_state_dict(checkpoint['model_state_dict'])
        self.lstm_model.eval()
        self.speed_max = checkpoint.get('speed_max', 100.0)
        print(" [+] Model 3 (PyTorch LSTM) loaded.")

        # 4. NLP Classifier (TF-IDF + Logistic Regression)
        nlp_path = os.path.join(models_dir, "nlp_classifier_v1.pkl")
        nlp_pack = joblib.load(nlp_path)
        self.tfidf_vectorizer = nlp_pack['vectorizer']
        self.nlp_model = nlp_pack['model']
        print(" [+] Model 4 (TF-IDF + LogReg NLP) loaded.")

    def predict_incident(self, feature_dict: dict) -> dict:
        """
        Runs Random Forest to determine if telemetry indicates a genuine incident.
        """
        import pandas as pd
        vector = [feature_dict.get(k, 0.0) for k in self.rf_features]
        df_vec = pd.DataFrame([vector], columns=self.rf_features)
        proba = self.rf_model.predict_proba(df_vec)[0]
        is_incident = bool(proba[1] >= 0.45) # Sensitivity threshold
        return {
            'is_incident': is_incident,
            'confidence': float(proba[1] if is_incident else proba[0]),
            'incident_probability': float(proba[1])
        }

    def predict_severity(self, feature_dict: dict) -> dict:
        """
        Runs XGBoost to classify incident severity into Low, Moderate, High, Critical.
        """
        import pandas as pd
        vector = [feature_dict.get(k, 0.0) for k in self.rf_features]
        df_vec = pd.DataFrame([vector], columns=self.rf_features)
        probas = self.xgb_model.predict_proba(df_vec)[0]
        predicted_idx = int(np.argmax(probas))
        severity_level = predicted_idx + 1 # 1 to 4
        label = self.class_mapping.get(predicted_idx, 'Moderate')
        return {
            'severity_level': severity_level,
            'severity_label': label,
            'probabilities': [float(p) for p in probas]
        }

    def forecast_speed(self, recent_speeds: list) -> float:
        """
        Runs LSTM on the last 5 speed readings (km/h) to predict speed 15 min ahead.
        """
        # Ensure length is 5
        if len(recent_speeds) < 5:
            recent_speeds = [recent_speeds[-1] if recent_speeds else 45.0] * 5
        speeds = np.array(recent_speeds[-5:], dtype=np.float32) / self.speed_max
        x_tensor = torch.tensor(speeds).view(1, 5, 1)
        with torch.no_grad():
            pred_norm = self.lstm_model(x_tensor).item()
        pred_kmh = float(np.clip(pred_norm * self.speed_max, 5.0, 90.0))
        return round(pred_kmh, 1)

    def classify_text(self, text: str) -> dict:
        """
        Runs NLP pipeline on text reports to flag emergency situations.
        Guards against empty / out-of-vocabulary inputs where zero TF-IDF tokens
        would otherwise fall back to the classifier intercept bias.
        """
        cleaned = (text or "").strip()
        if not cleaned or len(cleaned) < 3:
            return {
                'is_emergency': False,
                'confidence': 0.0,
                'emergency_probability': 0.0,
                'matched_tokens': 0,
                'reason': 'text_too_short'
            }
        vec = self.tfidf_vectorizer.transform([cleaned])
        matched_tokens = int(vec.nnz)
        if matched_tokens == 0:
            return {
                'is_emergency': False,
                'confidence': 0.0,
                'emergency_probability': 0.0,
                'matched_tokens': 0,
                'reason': 'no_recognized_vocabulary'
            }
        probas = self.nlp_model.predict_proba(vec)[0]
        is_emergency = bool(probas[1] > 0.5)
        return {
            'is_emergency': is_emergency,
            'confidence': float(probas[1] if is_emergency else probas[0]),
            'emergency_probability': float(probas[1]),
            'matched_tokens': matched_tokens,
            'reason': 'tfidf_logreg'
        }

# Global singleton
ml_engine = MLInferenceEngine()
