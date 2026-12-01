# Phase 11 - Testing and Viva Preparation

## The rule

Say only what you can show. A file, screenshot, or UI label is not proof by itself.

## Questions a reviewer may ask

| Question | Honest answer today |
| --- | --- |
| Is the frontend live? | Yes. It builds and receives FastAPI WebSocket snapshots. |
| Is weather live? | Yes, when Open-Meteo is reachable. |
| Are CCTV videos live city cameras? | No. They are recorded-video replay. |
| Is Kafka driving the dashboard? | Yes. Native Kafka `4.1.2` KRaft (`:9092`) carries all 6 topics with live partitions and offsets. |
| Is Spark running? | Yes. PySpark `4.3.0` runs the 4-stream join and emits `fused-events` every 3 seconds. |
| Are GPS, traffic sensors, and audio live? | No. GPS fleet, corridor speeds, and acoustic dB telemetry are synchronized simulators. |
| Is routing real? | Yes. Dijkstra runs over `6,792` Central Delhi OSM nodes using LSTM forecast speeds, `550 m` incident penalties, and `35×` computed bypass diversions. |

## Measurements to collect before final submission

- video precision, recall, F1, and false alarms;
- severity macro-F1 and confusion matrix;
- forecasting MAE/RMSE against a baseline;
- Kafka throughput and restart recovery;
- Spark batch duration and late-event handling;
- event-to-dashboard latency;
- route calculation time and route changes after a closure.

Keep commands and raw results. Do not hard-code the numbers in the dashboard.

Next: `13_PHASE_12_STREAM_JOINS_AND_FORENSIC_AUDITING.md`.
