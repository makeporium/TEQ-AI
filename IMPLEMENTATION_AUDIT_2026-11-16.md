# CityPulse Implementation Audit

Audit date: 16 November 2026

## Bottom line

CityPulse is a working local prototype with a real FastAPI backend, a React dashboard, a working WebSocket connection, SQLite storage, saved ML model files, live weather retrieval, YOLO object detection on recorded videos, and a NetworkX route calculation on a cached Delhi road graph.

It is **not yet an end-to-end Kafka and Spark Big Data streaming system**. Kafka consumption, a running Spark sink, road-sensor data, audio data, a validated crash model, and computed civilian diversion still require implementation and real-world testing.

## Fixes applied after this audit

- The random backend incident loop was removed. It now creates a debounced **possible incident** only when the recorded-video YOLO overlap heuristic raises a flag. The event is clearly labelled `recorded_video_replay` and `manual_review_required`.
- Fake FPS, fake event totals, fake Kafka offsets, fake partitions, and fake telemetry transport labels were removed from the backend's live state.
- The dashboard now labels recorded replay, simulated GPS, live weather, and unconnected source types separately. The fixed fallback ambulance route was removed. Traffic/diversion graphics are labelled as scenarios, not live predictions.
- The pipeline screen no longer presents Kafka/Spark as connected, removes fabricated model scores, and identifies local replay payloads as non-Kafka.
- SOS auto-dispatch now compares calculated graph-route ETAs instead of straight-line distance. Dispatch routing receives the selected incident's forecast speed.
- CCTV and SOS browser calls now use the configured API service rather than hard-coded `127.0.0.1` URLs. Set `VITE_API_BASE_URL` and `VITE_WS_URL` for a separate deployment.
- The Kafka producer now puts CCTV `lat` and `lng` at the top level, matching the Spark starter schema. Kafka/PySpark dependencies are listed explicitly.

## The BDA project requirement and current evidence

| Required outcome | Current state | Evidence | Honest description |
| --- | --- | --- | --- |
| Unified multi-source stream | Partial | `backend/kafka_consumer.py` combines recorded-camera replay and weather in one Python loop | Local replay; not a unified brokered stream |
| Video / CCTV analysis | Partial and real | `cctv/yolo_accident_analyzer.py` loads real MP4 files, runs YOLOv8, and saves an annotated frame | Real vehicle detection; collision rule is heuristic and not a validated accident model |
| Ambulance GPS | Simulated | Five ambulance locations move using random coordinate changes | Simulated fleet positions, not GPS telemetry |
| Weather data | Real | `backend/weather_service.py` requests Open-Meteo and caches results | Live Delhi weather when the network is available |
| Audio-event analysis | Not implemented | No audio dataset, trained audio model, microphone input, or audio worker is present | UI/producer payloads are simulated |
| Road traffic sensors | Not implemented | No active sensor source is exposed by the backend | No sensor data is shown as live |
| Historical accident records | Partial | US Accidents data was sampled/cleaned and used for model training | Offline tabular data, not live incident reports |
| Incident detection | Partial and conceptually mislabeled | Random Forest is trained with `Severity >= 3` versus `< 3` | A high-severity classifier, not incident-versus-no-incident detection |
| Severity classification | Real model, limited validation | Saved XGBoost model is loaded and returns a class | Uses a 200k sample and SMOTE; measured results need a reproducible report and leakage review |
| Traffic prediction | Real model on simulated data | Saved PyTorch LSTM is loaded | Forecasts synthetic road-speed sequences, not observed traffic sensor data |
| Text/SOS classification | Real model and API path | TF-IDF + Logistic Regression model; `/api/incidents/report` | Real inference on typed text; training labels come from constructed data and need documentation |
| Traffic-aware ambulance routing | Partial | `backend/graph_router.py` runs NetworkX shortest path on cached graph | SOS auto-selection compares route ETA; forecast data is still synthetic and route-specific traffic weights are incomplete |
| Civilian diversion | Not implemented | Green route in `CityOperationsMap.jsx` is labelled as a static scenario | No computed diversion output |
| Kafka | Designed, not integrated | `kafka/docker-compose.yml` and `kafka/kafka_producer_simulator.py` exist | Docker is unavailable on this machine; backend does not consume from Kafka |
| Spark Structured Streaming | Designed, not integrated | `spark/streaming_feature_join.py` exists | Not installed/run in this environment; output only writes to console and is not read by FastAPI |
| Live dashboard | Partial and working | React build passes; WebSocket snapshot works; map accepts backend incidents/ambulances | Live state reaches the dashboard; remaining scenario graphics are explicitly labelled |
| Persistence | Working | SQLite tables and history endpoints exist | Incidents and dispatches persist locally |

## What was successfully run during this audit

- `python -m compileall backend cctv data kafka ml spark` completed without syntax errors.
- Core imports for FastAPI, joblib, PyTorch, OpenCV, and NetworkX succeeded.
- The backend at port 8000 returned healthy status and loaded all four model files.
- `/api/incidents`, `/api/cctv/current`, `/api/kafka/latest-payload`, and `/api/weather/current` returned data.
- A WebSocket connection to `/ws/telemetry` received an initial snapshot containing five ambulances, incidents, events, and metrics.
- The routing class returned a route from the cached Delhi graph.
- `npm run build` completed successfully.
- `npm run lint` completed with warnings only. The warnings are unused imports/catch variables, not build failures.

## Important problems found

### P0: claims that are currently false or misleading

1. The dashboard's pipeline tab claims three Kafka brokers, a Spark rate of 18,400 records/second, 7.7M model training, model metrics such as 94.2% accuracy, and a 48,210-node graph. These values are hard-coded and disagree with the real code/data. The cached graph reported 6,792 nodes and 16,650 edges during startup.
2. `CURRENT_BUILD_STATUS.md` calls Kafka and Spark “simulated”, but the interface still labels their payloads as live ingestion. The user must be able to tell simulation, replay, and live sources apart.
3. The Random Forest model is called an incident detector, but its training target is `Severity >= 3`. Because every US Accidents row is already an accident, it cannot distinguish an incident from normal traffic/noise.
4. The YOLO logic calls overlapping vehicle boxes a collision. This is only a heuristic. Standard YOLO detects vehicles, not crashes. It needs labelled evaluation before it may be described as accident detection.
5. The LSTM uses generated speed sequences (`data/generate_speed_sequences.py`), so its score is not evidence of prediction on real road-sensor data.

### P1: broken or incomplete data flow

1. The Python stream loop calls YOLO once per tick, but the YOLO collision result is only placed in the Kafka-inspector payload. It is not used to create an incident or feed the classifiers.
2. New backend incidents are created from random weather/context flags, random speed histories, random incident types, and random Delhi road positions. This is why the dashboard changes even when a camera scene does not justify a new incident.
3. `kafka/kafka_producer_simulator.py` can publish to Kafka if a broker exists, but `backend/kafka_consumer.py` is not a Kafka consumer. It neither subscribes to topics nor uses producer messages.
4. The producer’s CCTV schema stores coordinates inside `coordinates`, while Spark expects top-level `lat` and `lng`. Spark would parse null coordinates from those producer messages.
5. Spark writes joined data to the console only. It never sends a feature vector or decision to the backend, database, or frontend.
6. `requirements.txt` comments out both Kafka and PySpark dependencies. Docker was unavailable during this audit, so the broker configuration could not be started or verified.
7. Routing defaults to a fixed predicted speed. `dispatch_ambulance` does not supply the LSTM forecast to `compute_dijkstra_route`; weather contributes a rain factor, but road-specific forecasted speed does not.
8. The SOS “nearest ambulance” is chosen by straight-line latitude/longitude distance, before route travel time is calculated. That is not the promised traffic-aware fleet optimisation.
9. The civilian diversion line, congestion circles, forecast curve, corridor delays, hospital state, and several map elements are fixed UI data.

### P2: frontend and quality issues

1. The live map correctly receives backend incidents, ambulances, and dispatched route polylines via WebSocket. Its traffic prediction and diversion parts are still presentation data.
2. The main REST API service works through the Vite development proxy. It will need an environment-configured backend URL for a separately deployed production frontend; `window.location.origin` alone will not reach a separately hosted API.
3. The CCTV and SOS components bypass the proxy with `http://127.0.0.1:8000`. This works on the same machine only and will fail for another host, HTTPS, or deployment.
4. No automated tests exist for API routes, model feature contracts, schemas, routing behaviour, WebSocket delivery, or frontend state.
5. The backend health route reports models loaded as `true` constants rather than checking live model state.
6. The camera preview overwrites `public/cctv_live_frame.jpg`; this is fine for a local demo but unsuitable for concurrent users or deployment.

## Priority repair order

1. Update every UI/document claim so it has one of these labels: **real live**, **real replay**, **simulated**, or **planned**.
2. Replace the random incident-generation loop with a single truth path: recorded-video observation -> event schema -> backend -> decision -> WebSocket -> dashboard.
3. Add an explicit event schema and validation tests. Use the same schema in the producer, Kafka, Spark, backend, and frontend.
4. Install Docker, start Kafka, and implement a genuine consumer. Validate offsets, replay, restart recovery, and malformed-message handling.
5. Correct the Spark schema mismatch; write its output to a durable sink or backend consumer, not only the console.
6. Stop calling the Random Forest an incident detector. Either rename it to a high-severity predictor or train a real positive/negative incident classifier.
7. Evaluate the YOLO heuristic on manually labelled video windows. Report precision, recall, F1, and false alarms per video.
8. Replace synthetic traffic data with a cited road-speed time series before making a real forecasting claim.
9. Implement travel-time-based ambulance selection and route-specific speed weights; then make civilian diversion a computed output.
10. Add API, data-contract, routing, and frontend integration tests before the final demonstration.

## Safe viva wording today

Say: “We built a functioning local prototype. It uses recorded CCTV video with YOLO vehicle detection, live weather, saved ML models, SQLite, WebSockets, and a cached Delhi road graph. Kafka and Spark are designed and have starter code, but they are not yet connected to the running dashboard. Some telemetry streams and traffic forecasts are simulated for the prototype. Our next milestone is to replace those simulations with brokered, validated events.”

Do not say: “Kafka and Spark are live”, “YOLO proves accidents”, “the dashboard processes 18,400 records/sec”, “the model was trained on 7.7M records”, or “the LSTM is trained on real Delhi sensor traffic”, unless those claims are later demonstrated with repeatable evidence.
