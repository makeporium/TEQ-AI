# Phase 8 - Traffic Forecasting

## What a time series is

A time series is one value measured repeatedly in time. Example: speed on one road every five minutes.

```text
08:00 50 km/h -> 08:05 45 -> 08:10 35 -> 08:15 18
```

The goal is to use earlier values to estimate a future value.

## What exists now

`data/generate_speed_sequences.py` creates simulated traffic-speed patterns. `ml/train_lstm.py` trains an LSTM model on them. The backend can call that saved model.

## Important limitation

The current sequences are synthetic. A low error on generated patterns does not prove the model will predict real Delhi traffic.

## Simple words

- **Lookback:** earlier readings given to the model.
- **Horizon:** how far ahead it predicts.
- **MAE:** average size of prediction mistakes.
- **Baseline:** a simple prediction to beat, such as “next speed equals current speed.”

## Do next

Find a cited road-speed dataset, split it by time, compare a simple baseline with the LSTM, and use route-specific forecasts only if they improve results.

Next: `10_PHASE_9_APACHE_SPARK_STREAMING_INTERNALS.md`.
