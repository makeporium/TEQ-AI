"""
Model 3 Training: PyTorch LSTM for Traffic Speed Forecasting
Time-Series Regression:
- Ingests last 5 timesteps (lookback = 5 * 5min = 25min)
- Predicts speed 15 minutes ahead (km/h)
Outputs: ml/models/lstm_traffic_v1.pt
"""

import os
import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
import numpy as np

print("[*] Training Model 3: PyTorch LSTM (Speed Forecasting)...")

NPZ_PATH = "data/speed_sequences.npz"
MODEL_OUTPUT = "ml/models/lstm_traffic_v1.pt"

data = np.load(NPZ_PATH)
X_raw = data['X']  # Shape: (N, 5, 1)
y_raw = data['y']  # Shape: (N, 1)

# Normalization constants (speed in 0..100 km/h)
SPEED_MAX = 100.0

X_norm = X_raw / SPEED_MAX
y_norm = y_raw / SPEED_MAX

# Train / Test split (80/20)
split_idx = int(len(X_norm) * 0.8)
X_train, X_test = torch.tensor(X_norm[:split_idx]), torch.tensor(X_norm[split_idx:])
y_train, y_test = torch.tensor(y_norm[:split_idx]), torch.tensor(y_norm[split_idx:])

train_dataset = TensorDataset(X_train, y_train)
train_loader = DataLoader(train_dataset, batch_size=64, shuffle=True)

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
        # Take the last time step representation
        last_step = out[:, -1, :]
        return self.fc(last_step)

model = TrafficLSTM()
criterion = nn.MSELoss()
optimizer = torch.optim.Adam(model.parameters(), lr=0.003)

epochs = 12
print(f"[*] Training LSTM across {epochs} epochs on CPU...")

for epoch in range(epochs):
    model.train()
    running_loss = 0.0
    for batch_x, batch_y in train_loader:
        optimizer.zero_grad()
        preds = model(batch_x)
        loss = criterion(preds, batch_y)
        loss.backward()
        optimizer.step()
        running_loss += loss.item() * len(batch_x)
    
    epoch_loss = running_loss / len(train_dataset)
    if (epoch + 1) % 3 == 0 or epoch == 0:
        print(f"  -> Epoch [{epoch+1}/{epochs}] - Loss (MSE): {epoch_loss:.5f}")

# Evaluation
model.eval()
with torch.no_grad():
    test_preds_norm = model(X_test).numpy()
    y_test_norm = y_test.numpy()
    
    # Invert scaling back to km/h
    test_preds_kmh = test_preds_norm * SPEED_MAX
    y_test_kmh = y_test_norm * SPEED_MAX
    
    mae = np.mean(np.abs(test_preds_kmh - y_test_kmh))
    rmse = np.sqrt(np.mean((test_preds_kmh - y_test_kmh) ** 2))

print(f"[+] Model 3 Evaluation:")
print(f"    - MAE:  {mae:.2f} km/h")
print(f"    - RMSE: {rmse:.2f} km/h")

# Save PyTorch checkpoint
torch.save({
    'model_state_dict': model.state_dict(),
    'model_config': {'input_size': 1, 'hidden_size': 48, 'num_layers': 2, 'output_size': 1},
    'speed_max': SPEED_MAX,
    'mae': float(mae),
    'rmse': float(rmse)
}, MODEL_OUTPUT)

print(f"[+] Saved PyTorch LSTM checkpoint to: {MODEL_OUTPUT} ({os.path.getsize(MODEL_OUTPUT) / 1024:.2f} KB)")
