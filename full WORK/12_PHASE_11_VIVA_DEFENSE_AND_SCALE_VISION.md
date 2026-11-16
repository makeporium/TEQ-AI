# Phase 11 - Testing and Viva Preparation

## The rule

Say only what you can show. A file, screenshot, or UI label is not proof by itself.

## Questions a reviewer may ask

| Question | Honest answer today |
| --- | --- |
| Is the frontend live? | Yes. It builds and receives FastAPI WebSocket snapshots. |
| Is weather live? | Yes, when Open-Meteo is reachable. |
| Are CCTV videos live city cameras? | No. They are recorded-video replay. |
| Is Kafka driving the dashboard? | No. Kafka starter code exists but is not integrated. |
| Is Spark running? | No. A starter join script exists. |
| Are GPS, traffic sensors, and audio live? | No. They are simulated or absent. |
| Is routing real? | A real graph shortest-path calculation is used, but fleet optimisation/forecasted weights are incomplete. |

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
