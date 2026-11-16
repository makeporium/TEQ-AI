# TEQ Master Course: From Zero to Full-Stack Distributed Autonomous Smart City System

> **Project Name:** TEQ (*That Escalated Quickly*)  
> **Subheading:** *See it. Understand it. Respond before it spreads.*  
> **Mission:** Build a production-grade, multimodal, real-time emergency response and traffic optimization platform.

---

## Welcome to the Master Course

This course is designed to take you from **absolute ground zero** to a developer who can design, code, debug, explain, and defend every single layer of an enterprise-grade distributed AI system.

You are not going to passively copy-paste code. You are going to understand **why** every technology was invented, **how** its internals operate down to the operating system and byte level, **where** its data is stored on disk, and **how to write the code yourself**.

Whether your professor asks you:
- *"Where is Kafka's database stored and how does its offset management work?"*
- *"Why can't you train an accident detector using just the US Accidents dataset?"*
- *"How does Dijkstra's algorithm dynamically reroute an ambulance when an accident blocks a road segment?"*
- *"Why did you use Spark micro-batching instead of pure event-by-event streaming?"*

...you will be able to answer with complete technical authority and deep engineering clarity.

---

## Course Curriculum & Module Index

The course is divided into **15 comprehensive modules** matching the real-world engineering lifecycle:

| Module | File | Core Topics & Technologies |
| :--- | :--- | :--- |
| **00** | [00_ORIENTATION_AND_SYLLABUS.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/00_ORIENTATION_AND_SYLLABUS.md) | Course philosophy, mental models, hardware-aware engineering, master roadmap. |
| **01** | [01_PHASE_0_FOUNDATIONS_AND_ARCHITECTURE.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/01_PHASE_0_FOUNDATIONS_AND_ARCHITECTURE.md) | Distributed architectures, Event-Driven Architecture (EDA), Node.js vs Python, React 19 + Vite, UI mock vs real telemetry. |
| **02** | [02_PHASE_1_BIG_DATA_PROFILING_AND_CURATION.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/02_PHASE_1_BIG_DATA_PROFILING_AND_CURATION.md) | RAM, virtual memory & OS paging, why 3GB CSV crashes 8GB RAM, Python chunking generators, stratified sampling, video curation. |
| **03** | [03_PHASE_2_COMPUTER_VISION_YOLO_AND_TRACKING.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/03_PHASE_2_COMPUTER_VISION_YOLO_AND_TRACKING.md) | Image tensors, CNNs, YOLO single-stage detection, anchor-free models, IoU, NMS, ByteTrack Kalman filtering, perspective homography. |
| **04** | [04_PHASE_3_ACCIDENT_DETECTION_AND_TEMPORAL_MODELS.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/04_PHASE_3_ACCIDENT_DETECTION_AND_TEMPORAL_MODELS.md) | Vehicle kinematics, collision heuristics (deceleration, angle), temporal feature extraction, baseline classification, false alarm mitigation. |
| **05** | [05_PHASE_4_BACKEND_FASTAPI_AND_WEBSOCKETS.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/05_PHASE_4_BACKEND_FASTAPI_AND_WEBSOCKETS.md) | HTTP REST vs WebSockets vs SSE vs gRPC, ASGI & Uvicorn, Python asyncio event loops, Pydantic schemas, React live streaming hook. |
| **06** | [06_PHASE_5_APACHE_KAFKA_INTERNALS_DEEP_DIVE.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/06_PHASE_5_APACHE_KAFKA_INTERNALS_DEEP_DIVE.md) | Is Kafka a database? Commit logs, segment files (`.log`, `.index`), OS PageCache & Zero-Copy, KRaft consensus, consumer lag, 8GB RAM tuning. |
| **07** | [07_PHASE_6_SEVERITY_PREDICTION_AND_TABULAR_ML.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/07_PHASE_6_SEVERITY_PREDICTION_AND_TABULAR_ML.md) | US Accidents 7.7M rows, feature engineering, data leakage prevention, ColumnTransformers, Random Forest vs XGBoost, class weighting, Joblib. |
| **08** | [08_PHASE_7_ROAD_NETWORKS_OSM_AND_DYNAMIC_DIJKSTRA.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/08_PHASE_7_ROAD_NETWORKS_OSM_AND_DYNAMIC_DIJKSTRA.md) | Graph theory, OpenStreetMap (OSM) data, OSMnx & NetworkX, Dijkstra's algorithm, dynamic traffic multipliers, ambulance dispatch, green corridor preemption. |
| **09** | [09_PHASE_8_TIME_SERIES_TRAFFIC_FORECASTING.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/09_PHASE_8_TIME_SERIES_TRAFFIC_FORECASTING.md) | Traffic flow theory (Greenshields model), lag features, baseline models, RNNs, LSTM gate mathematics, GRU, sequence windowing, MAE/RMSE. |
| **10** | [10_PHASE_9_APACHE_SPARK_STREAMING_INTERNALS.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/10_PHASE_9_APACHE_SPARK_STREAMING_INTERNALS.md) | Distributed memory, Driver vs Executors, Spark Structured Streaming, 30s micro-batching, event time vs processing time, watermarks, checkpoints. |
| **11** | [11_PHASE_10_MULTIMODAL_SENSOR_FUSION.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/11_PHASE_10_MULTIMODAL_SENSOR_FUSION.md) | Multimodal fusion (Early vs Late vs Hybrid), handling sensor dropouts, Bayesian confidence scoring, NOW/NEXT/WHY explainable AI logic. |
| **12** | [12_PHASE_11_VIVA_DEFENSE_AND_SCALE_VISION.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/12_PHASE_11_VIVA_DEFENSE_AND_SCALE_VISION.md) | 50+ master viva questions & answers, answering hard examiner questions, unlimited resource vision (V2X, 10k 4K streams, SUMO digital twin). |
| **13** | [13_PHASE_12_STREAM_JOINS_AND_FORENSIC_AUDITING.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/13_PHASE_12_STREAM_JOINS_AND_FORENSIC_AUDITING.md) | PySpark Structured Streaming spatial-temporal watermarked joins, Kafka KRaft simulator, courtroom-admissible forensic incident dossiers. |
| **14** | [14_PHASE_13_CITIZEN_SOS_AND_VISION_GENERALIZATION.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/14_PHASE_13_CITIZEN_SOS_AND_VISION_GENERALIZATION.md) | Bystander Citizen SOS text ingestion via TF-IDF NLP, Dempster-Shafer acoustic-visual evidence pooling, CCTV normal vs accident generalization. |
| **15** | [15_PHASE_14_IEEE_FINAL_PROJECT_RESEARCH_PAPER.md](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/full%20WORK/15_PHASE_14_IEEE_FINAL_PROJECT_RESEARCH_PAPER.md) | Official IEEE academic capstone report: abstract, mathematical formulations, experimental benchmarks, top 10 viva defense questions. |

---

## How to Study This Course

1. **Read in Sequence:** Each module builds upon concepts introduced in the previous one. Don't jump to Spark before understanding Kafka and OS memory.
2. **Predict, Code, Run:** Whenever a code snippet is provided, examine it, type it out, predict its output, run it, and inspect the variables.
3. **Break Things Deliberately:** Send malformed JSON to Kafka, kill the consumer while the producer is running, feed an empty dataframe into the model, disconnect the WebSocket. Real engineering mastery comes from watching how systems fail.
4. **Use the Viva Question Sections:** At the end of every chapter, test yourself with the Viva questions. Practice explaining the answers out loud without looking at the text.

Let's begin with **Module 01: Foundations, Reproducibility & Modern Architecture**.
