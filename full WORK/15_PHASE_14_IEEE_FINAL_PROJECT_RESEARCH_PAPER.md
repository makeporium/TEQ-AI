# Phase 14 - Final Report and Project Story

## Write the report in this order

1. **Problem:** emergency information is split across systems, slowing decisions.
2. **Objective:** combine selected city signals, analyse them, and show a transparent response recommendation.
3. **Method:** describe each source, event flow, model, database, routing method, and dashboard.
4. **Implementation:** clearly separate working, replayed, simulated, and planned parts.
5. **Evaluation:** present only repeatable metrics and test scenarios.
6. **Limitations:** recorded CCTV, simulated fleet/sensors, missing Kafka/Spark integration, synthetic traffic data, heuristic crash rule.
7. **Future work:** real broker, Spark sink, validated video model, real traffic speeds, route-aware fleet selection, and secure deployment.

## Abstract template in simple words

“CityPulse is a local prototype for studying how urban emergency information can be brought into one dashboard. The implemented prototype uses recorded CCTV video with YOLO vehicle detection, live weather, saved machine-learning models, a cached Delhi road graph, SQLite storage, FastAPI, WebSockets, and a React interface. It demonstrates local incident handling and route visualisation. Kafka and Spark components are designed as the next integration stage; several telemetry streams remain simulated. The project therefore presents an honest prototype and a clear path to a complete Big Data streaming architecture.”

## Final checklist

- Every claim has evidence.
- Every diagram matches the code actually being demonstrated.
- Every result says whether its input was real, replayed, or simulated.
- The limitations section is clear.
- The report uses the exact audit status in `IMPLEMENTATION_AUDIT_2026-11-16.md`.
