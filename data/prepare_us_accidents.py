"""
Data Preprocessing Pipeline: US Accidents Dataset
Transforms the raw multi-gigabyte US Accidents dataset into:
1. data/accidents_clean.parquet (Feature-engineered tabular dataset for Models 1 & 2)
2. data/nlp_corpus.parquet (Text dataset for Model 4)
"""

import os
import pandas as pd
import numpy as np

RAW_DATA_PATH = "All datasets/US Accidents Dataset/part1.csv"
OUTPUT_PARQUET = "data/accidents_clean.parquet"
OUTPUT_NLP = "data/nlp_corpus.parquet"
TARGET_SAMPLES = 200000

print(f"[*] Starting extraction from {RAW_DATA_PATH}...")

use_cols = [
    'Severity', 'Start_Time', 'Start_Lat', 'Start_Lng',
    'Temperature(F)', 'Humidity(%)', 'Visibility(mi)', 'Wind_Speed(mph)',
    'Precipitation(in)', 'Traffic_Signal', 'Junction', 'Crossing',
    'Sunrise_Sunset', 'Description'
]

chunks = []
nlp_incident_texts = []
collected = 0

chunksize = 50000
for chunk_idx, chunk in enumerate(pd.read_csv(RAW_DATA_PATH, usecols=use_cols, chunksize=chunksize, low_memory=False)):
    # Drop rows missing crucial target or coordinates
    clean_chunk = chunk.dropna(subset=['Severity', 'Start_Time', 'Start_Lat', 'Start_Lng']).copy()
    
    # Fill numerical columns with median
    num_cols = ['Temperature(F)', 'Humidity(%)', 'Visibility(mi)', 'Wind_Speed(mph)', 'Precipitation(in)']
    for col in num_cols:
        clean_chunk[col] = clean_chunk[col].fillna(clean_chunk[col].median() if not clean_chunk[col].isna().all() else 0.0)
    
    # Encode booleans to 0/1
    for col in ['Traffic_Signal', 'Junction', 'Crossing']:
        clean_chunk[col] = clean_chunk[col].astype(bool).astype(int)
        
    # Encode Sunrise_Sunset (Day=1, Night=0)
    clean_chunk['Is_Day'] = (clean_chunk['Sunrise_Sunset'] == 'Day').astype(int)
    
    # Feature engineering from timestamp
    dates = pd.to_datetime(clean_chunk['Start_Time'], errors='coerce')
    clean_chunk['Hour'] = dates.dt.hour.fillna(12).astype(int)
    clean_chunk['DayOfWeek'] = dates.dt.dayofweek.fillna(0).astype(int)
    clean_chunk['Month'] = dates.dt.month.fillna(6).astype(int)
    
    # Collect descriptions for NLP
    valid_texts = clean_chunk['Description'].dropna().astype(str)
    sample_texts = valid_texts[valid_texts.str.len() > 10].sample(n=min(len(valid_texts), 2500), random_state=42)
    nlp_incident_texts.extend(sample_texts.tolist())
    
    # Keep needed columns
    keep_cols = [
        'Severity', 'Start_Lat', 'Start_Lng',
        'Temperature(F)', 'Humidity(%)', 'Visibility(mi)', 'Wind_Speed(mph)',
        'Precipitation(in)', 'Traffic_Signal', 'Junction', 'Crossing', 'Is_Day',
        'Hour', 'DayOfWeek', 'Month'
    ]
    chunks.append(clean_chunk[keep_cols])
    collected += len(clean_chunk)
    print(f"  -> Processed chunk {chunk_idx + 1}: collected {collected:,} records...")
    
    if collected >= TARGET_SAMPLES:
        break

df_all = pd.concat(chunks, ignore_index=True).iloc[:TARGET_SAMPLES]
print(f"[*] Final tabular dataset shape: {df_all.shape}")
print(f"[*] Severity distribution:\n{df_all['Severity'].value_counts().sort_index()}")

# Save to optimized parquet
df_all.to_parquet(OUTPUT_PARQUET, index=False, compression='snappy')
print(f"[+] Saved tabular parquet: {OUTPUT_PARQUET} ({os.path.getsize(OUTPUT_PARQUET) / (1024*1024):.2f} MB)")

# Build NLP corpus with balanced incident (1) and non-incident (0) texts
incident_sample = list(set(nlp_incident_texts))[:10000]
non_incident_sample = [
    "Traffic is moving smoothly on the main expressway with no slowdowns.",
    "Road clear, normal commuting speed observed across all lanes.",
    "Sunny and clear day with normal urban traffic conditions.",
    "Pedestrians crossing safely at the signal. All transit on schedule.",
    "Heading to work along the boulevard, clear roads ahead.",
    "Delivery van proceeding normally through the outer circle.",
    "Light afternoon vehicular flow, signals operating on standard cycle.",
    "Routine patrol report: no hazards or obstructions spotted on route.",
    "Public bus service operating on time with no corridor congestion.",
    "Clear weather, dry asphalt, optimal driving conditions across the sector."
] * 1000  # Expand to 10,000 non-incident samples

df_nlp = pd.DataFrame({
    'text': incident_sample + non_incident_sample,
    'label': [1] * len(incident_sample) + [0] * len(non_incident_sample)
}).sample(frac=1.0, random_state=42).reset_index(drop=True)

df_nlp.to_parquet(OUTPUT_NLP, index=False, compression='snappy')
print(f"[+] Saved NLP corpus parquet: {OUTPUT_NLP} ({len(df_nlp):,} rows, {os.path.getsize(OUTPUT_NLP) / (1024*1024):.2f} MB)")
print("[+] Data preprocessing complete!")
