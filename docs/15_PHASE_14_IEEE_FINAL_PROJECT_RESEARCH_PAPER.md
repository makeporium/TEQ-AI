# Phase 14 - Final Report and Project Story

## Write the report in this order

1. **Problem:** emergency information is split across systems, slowing decisions.
2. **Objective:** combine selected city signals, analyse them, and show a transparent response recommendation.
3. **Method:** describe each source, event flow, model, database, routing method, and dashboard.
4. **Implementation:** clearly separate live (`Kafka`, `Spark`, `Open-Meteo`, `OSM Dijkstra`), replayed (`CCTV MP4s`), and simulated (`GPS fleet`, `loop sensors`, `acoustic dB`) components.
5. **Evaluation:** present only repeatable metrics and test scenarios.
6. **Limitations:** recorded CCTV replay, simulated fleet/sensors/audio, synthetic LSTM/templated NLP negatives, heuristic IoU crash rule, CPU-bound YOLO speed.
7. **Future work:** GPU/ONNX vision with velocity tracking, real loop-detector speed logs, physical ATCS signal integration, and multi-broker scaling.

## Abstract template in simple words

“CityPulse is a local multi-modal prototype for urban emergency monitoring and dispatch. The implemented system connects recorded CCTV video analyzed with YOLOv8n, live Open-Meteo weather, simulated corridor/acoustic/fleet streams, native Apache Kafka 4.1.2 (KRaft), PySpark 4.3.0 Structured Streaming joins, four trained ML/DL models, an OpenStreetMap Delhi road graph with Dijkstra dispatch and diversion routing, SQLite persistence, FastAPI WebSockets, and a four-tab React interface including an interactive Video AI & YOLO Inspector. In keeping with honest evaluation, simulated and recorded inputs are explicitly disclosed alongside a clean path to municipal sensor deployment.”

## Final checklist

- Every claim has evidence.
- Every diagram matches the code actually being demonstrated.
- Every result says whether its input was real, replayed, or simulated.
- The limitations section is clear.
- The report matches the verified build state in [CURRENT_BUILD_STATUS.md](CURRENT_BUILD_STATUS.md).
