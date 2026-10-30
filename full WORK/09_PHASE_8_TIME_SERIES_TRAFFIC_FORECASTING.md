# Module 09: Time-Series Traffic Forecasting & Deep Learning (Phase 8)

> *"Accidents don't just block roads—they cause shockwaves that ripple backward through a city's road network. Predicting traffic 30 minutes in advance allows police to divert cars before the gridlock forms."*

---

## 0. What is Time-Series Data? (From Absolute Zero)

Most machine learning problems use **Cross-Sectional Tabular Data**:
- In Phase 6 (Severity), each row is an independent accident.
- If you shuffle the rows in Phase 6, the data still makes 100% sense because row 10 has no chronological dependency on row 9.

**Time-Series Data is fundamentally different:**
- It is a sequence of observations recorded at **successive, evenly spaced points in time**:
  $$\{y_1, y_2, y_3, \dots, y_t\}$$
- *Example:* A road sensor recording traffic speed every 5 minutes:
  `[08:00 -> 55 km/h, 08:05 -> 52 km/h, 08:10 -> 48 km/h, 08:15 -> 20 km/h (Crash!)]`
- **The Golden Rule of Time-Series:** **You can NEVER shuffle time-series data!** Shuffling destroys temporal autocorrelation (the relationship between what happened 5 minutes ago and what is happening now). You can only split data chronologically (e.g., train on Monday–Thursday, test on Friday).

---

## 1. Traffic Dynamics: The Fundamental Flow Equations

In civil and traffic engineering, traffic movement obeys fluid-like hydrodynamic laws formalized by **Greenshields' Model**:

$$q = k \cdot v$$

Where:
- $q = \text{Flow rate (Vehicles per hour passing a sensor)}$
- $k = \text{Density (Vehicles per kilometer of road)}$
- $v = \text{Space Mean Speed (km/h)}$

```
      Flow (q)
        ^
        |          / \  <-- Capacity / Peak Flow (Free-flow speed begins to drop)
        |         /   \
        |        /     \
        |       /       \
        |      /         \  <-- Congested Shockwave Regime (Speed -> 0, Density -> Jam Density)
        +-----------------------------> Density (k)
              0            Jam Density (k_jam)
```

When an accident happens, density ($k$) spikes toward $k_{jam}$. The traffic flow collapses to zero, and a **backward-propagating shockwave** travels upstream at $-15\text{ to }-25\text{ km/h}$.

---

## 2. Time-Series Baselines: Why You Must Never Start with an LSTM

A recurring blunder in student projects is jumping straight to a complex Deep Learning LSTM.  
When an examiner asks: *"What was your baseline MAE?"* and you have no answer, your project loses academic credibility.

### The 3 Mandatory Baselines to Beat:
1. **Naive Persistence Model:**
   $$\hat{y}_{t+h} = y_t$$
   *(Assumption: "Traffic 30 minutes from now will be whatever traffic is right now.")*
2. **Historical Seasonal Mean:**
   $$\hat{y}_{t+h} = \frac{1}{N} \sum_{i=1}^N y_{\text{same day, same hour in past weeks}}$$
   *(Assumption: "Traffic this Friday at 5:00 PM will equal the average of the last 4 Friday 5:00 PMs.")*
3. **Autoregressive / Lag-Feature Gradient Boosting (XGBoost):**
   Predict traffic using explicit lagged features:
   $$\hat{y}_t = f(y_{t-1}, y_{t-2}, y_{t-3}, y_{t-24}, \text{DayOfWeek})$$

**Only if an LSTM/GRU statistically beats these three baselines is its computational overhead justified!**

---

## 3. Deep Learning for Sequences: RNN vs. LSTM vs. GRU

### A. The Vanishing Gradient Problem in Vanilla RNNs
In a standard Recurrent Neural Network (RNN), hidden state $h_t = \tanh(W x_t + U h_{t-1})$.  
When backpropagating errors across 60 time steps, the gradients are multiplied repeatedly by weight matrix $W$. If $W < 1$, the gradient shrinks exponentially to zero (**Vanishing Gradient**). The network completely forgets what happened 20 time steps ago!

### B. The LSTM (Long Short-Term Memory) Architecture
LSTMs solve this by introducing an explicit **Cell State ($C_t$)**—a constant conveyor belt where information can travel unchanged—regulated by **Three Gates**:

```
                       [ Input x_t ]
                             |
   +-------------------------+-------------------------+
   |                         |                         |
   v                         v                         v
[ Forget Gate (f_t) ]   [ Input Gate (i_t) ]     [ Output Gate (o_t) ]
"What past traffic      "What new sensor data    "What should the next
 trend should I drop?"   should I store in RAM?"  prediction hidden state be?"
```

#### The Mathematical Equations of an LSTM Cell:
1. **Forget Gate:**
   $$f_t = \sigma(W_f \cdot [h_{t-1}, x_t] + b_f)$$
   *(Outputs 0 to 1: 0 means completely wipe out past memory, 1 means retain completely)*
2. **Input Gate & Candidate State:**
   $$i_t = \sigma(W_i \cdot [h_{t-1}, x_t] + b_i)$$
   $$\tilde{C}_t = \tanh(W_c \cdot [h_{t-1}, x_t] + b_c)$$
3. **Updating the Cell State:**
   $$C_t = f_t \odot C_{t-1} + i_t \odot \tilde{C}_t$$
4. **Output Gate & Hidden State:**
   $$o_t = \sigma(W_o \cdot [h_{t-1}, x_t] + b_o)$$
   $$h_t = o_t \odot \tanh(C_t)$$

---

## 4. Sequence Windowing (Sliding Window Algorithm)

To train an LSTM on continuous traffic sensor readings (speeds recorded every 5 minutes):

```
Raw Series: [45, 48, 52, 50, 42, 38, 20, 15, 12, 14, 25, 30] km/h

Sliding Window (Lookback Window = 4, Horizon = 1):
Window 1: X = [45, 48, 52, 50]  --> Target Y = 42
Window 2: X = [48, 52, 50, 42]  --> Target Y = 38
Window 3: X = [52, 50, 42, 38]  --> Target Y = 20  <-- Crash occurs here!
```

---

## 5. Python Code: PyTorch LSTM Traffic Forecaster

Here is the clean PyTorch code implementing the sequence windowing and LSTM model:

```python
# scripts/traffic_lstm.py
import torch
import torch.nn as nn
import numpy as np

# 1. Generate realistic synthetic traffic speed time-series (until real sensor CSV is loaded)
np.random.seed(42)
time_steps = 1000
# Sinusoidal daily commuter curve + random noise + accident shockwave drop at t=500
t = np.linspace(0, 10, time_steps)
speed_series = 45 + 15 * np.sin(2 * np.pi * t) + np.random.normal(0, 2, time_steps)
speed_series[500:540] = 12.0 + np.random.normal(0, 1, 40) # Accident drop!

# 2. Sequence Windowing
def create_sequences(data, seq_length=12, horizon=1):
    xs, ys = [], []
    for i in range(len(data) - seq_length - horizon + 1):
        x = data[i:(i + seq_length)]
        y = data[i + seq_length + horizon - 1]
        xs.append(x)
        ys.append(y)
    return np.array(xs), np.array(ys)

LOOKBACK = 12 # 12 time steps (e.g. past 60 minutes)
X, y = create_sequences(speed_series, seq_length=LOOKBACK)

# Convert to PyTorch Tensors: Shape [Batch, Sequence_Length, Features]
X_tensor = torch.tensor(X, dtype=torch.float32).unsqueeze(-1)
y_tensor = torch.tensor(y, dtype=torch.float32).unsqueeze(-1)

# 3. Define LSTM Network
class TrafficLSTM(nn.Module):
    def __init__(self, input_dim=1, hidden_dim=32, num_layers=2):
        super(TrafficLSTM, self).__init__()
        self.lstm = nn.LSTM(input_dim, hidden_dim, num_layers, batch_first=True)
        self.fc = nn.Linear(hidden_dim, 1)

    def forward(self, x):
        # x shape: [batch_size, seq_len, 1]
        out, (hn, cn) = self.lstm(x)
        # Take the hidden state of the very last time step
        last_hidden = out[:, -1, :]
        prediction = self.fc(last_hidden)
        return prediction

model = TrafficLSTM()
criterion = nn.MSELoss()
optimizer = torch.optim.Adam(model.parameters(), lr=0.01)

# 4. Train Model
print("[*] Training PyTorch Traffic Speed Forecaster...")
model.train()
for epoch in range(100):
    optimizer.zero_grad()
    predictions = model(X_tensor)
    loss = criterion(predictions, y_tensor)
    loss.backward()
    optimizer.step()
    if (epoch + 1) % 20 == 0:
        mae = torch.mean(torch.abs(predictions - y_tensor)).item()
        print(f"Epoch {epoch+1}/100 | MSE Loss: {loss.item():.4f} | MAE: {mae:.2f} km/h")

# 5. Predict Next Hour
model.eval()
with torch.no_grad():
    recent_speeds = torch.tensor(speed_series[-LOOKBACK:], dtype=torch.float32).view(1, LOOKBACK, 1)
    predicted_next_speed = model(recent_speeds).item()
    print(f"\n[+] Forecast: Speed 15 mins ahead is predicted to be: {predicted_next_speed:.1f} km/h")
```

---

## 6. Viva / Interview Questions on Time-Series Traffic Forecasting

### Q1: "Why do we use an LSTM instead of a standard feedforward neural network for traffic forecasting?"
> **Master Answer:**  
> "Traffic flow exhibits strong temporal autocorrelation, temporal lag dependencies, and non-stationary dynamics. A standard feedforward network treats each input independently and cannot preserve state across arbitrary time intervals. LSTMs maintain an explicit internal memory conveyor belt (Cell State) regulated by Forget, Input, and Output gates, which allows the network to selectively remember long-term diurnal rush-hour patterns while simultaneously reacting to sudden, transient velocity drops caused by accidents without suffering from vanishing gradients."

### Q2: "What evaluation metrics should be reported for traffic speed forecasting?"
> **Master Answer:**  
> "The primary metrics are:  
> 1. **MAE (Mean Absolute Error):** Measures average error in native units ($\text{km/h}$), providing an intuitive metric for operators.  
> 2. **RMSE (Root Mean Squared Error):** Penalizes large outlier forecast errors heavily, which is critical for identifying whether the model missed a sudden traffic collapse.  
> 3. **MAPE (Mean Absolute Percentage Error):** Quantifies relative error, though it must be guarded against division-by-zero during complete traffic standstills ($v = 0\text{ km/h}$)."
