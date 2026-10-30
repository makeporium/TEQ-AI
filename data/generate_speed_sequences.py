"""
Speed Sequences Generator for LSTM Traffic Forecaster
Generates sequential time-series speed data simulating urban corridors
Features:
- Lookback: 5 timesteps (t-4 to t)
- Target: Speed at t+3 (15 minutes in the future)
Saves: data/speed_sequences.npz
"""

import numpy as np
import os

print("[*] Generating sequential road speed telemetry for LSTM...")

# Seed for reproducibility
np.random.seed(42)

# Generate synthetic realistic multi-day traffic sensor time series (5-minute intervals)
# 30 days of data = 30 * 24 * 12 = 8640 timesteps per sensor corridor
num_corridors = 10
timesteps_per_corridor = 5000

all_X = []
all_y = []

for corridor in range(num_corridors):
    # Base free-flow speed for corridor (40 to 65 km/h)
    free_flow = np.random.uniform(45.0, 60.0)
    
    # Time vector in hours
    t_hours = np.linspace(0, timesteps_per_corridor * 5 / 60, timesteps_per_corridor)
    
    # Diurnal cycle (morning peak at 9 AM, evening peak at 7 PM)
    morning_peak = np.exp(-0.5 * ((t_hours % 24 - 9) / 1.5) ** 2)
    evening_peak = np.exp(-0.5 * ((t_hours % 24 - 19) / 2.0) ** 2)
    congestion_factor = 0.55 * morning_peak + 0.65 * evening_peak
    
    # Introduce random sudden incident bottlenecks
    incident_dips = np.zeros(timesteps_per_corridor)
    num_incidents = np.random.randint(15, 30)
    incident_times = np.random.randint(10, timesteps_per_corridor - 50, num_incidents)
    for it in incident_times:
        duration = np.random.randint(6, 18) # 30 to 90 minutes
        incident_dips[it:it+duration] += np.random.uniform(0.4, 0.7)
    
    # Compute instantaneous speed with noise
    speed_profile = free_flow * (1.0 - np.clip(congestion_factor + incident_dips, 0, 0.85))
    noise = np.random.normal(0, 2.5, timesteps_per_corridor)
    speed_series = np.clip(speed_profile + noise, 8.0, 75.0)
    
    # Create sliding windows: lookback=5, horizon=3 (15 min ahead)
    lookback = 5
    horizon = 3
    for i in range(len(speed_series) - lookback - horizon):
        all_X.append(speed_series[i : i + lookback])
        all_y.append(speed_series[i + lookback + horizon - 1])

X = np.array(all_X, dtype=np.float32)[:, :, np.newaxis] # Shape: (N, 5, 1)
y = np.array(all_y, dtype=np.float32)[:, np.newaxis]     # Shape: (N, 1)

OUTPUT_FILE = "data/speed_sequences.npz"
np.savez_compressed(OUTPUT_FILE, X=X, y=y)

print(f"[+] Successfully generated speed sequences: X={X.shape}, y={y.shape}")
print(f"[+] Saved to: {OUTPUT_FILE} ({os.path.getsize(OUTPUT_FILE) / (1024*1024):.2f} MB)")
