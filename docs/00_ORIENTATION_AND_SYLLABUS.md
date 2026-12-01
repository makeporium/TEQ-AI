# CityPulse Orientation and Simple Study Plan

Start with [CURRICULUM_OVERVIEW.md](CURRICULUM_OVERVIEW.md). It explains the project, the BDA requirement, and what is real versus simulated.

## The project in one minute

CityPulse is a local prototype of a road-emergency control room for Delhi. It takes information from several sources, tries to identify important road events, estimates severity, chooses an ambulance route, saves the result, and displays it in a web dashboard.

The project is called a Big Data Analytics project because the final design is meant to deal with many streams of different kinds of data, not just one spreadsheet.

## The problem we are trying to solve

During a road emergency, useful information is often scattered. A camera may see stopped vehicles, weather may show rain, a road sensor may show a speed drop, and an ambulance may be nearby. If people must check every system separately, response is slow.

CityPulse is an experiment in putting those signals together. It is not a replacement for emergency services or a deployed city system.

## The final design

```text
camera / GPS / weather / traffic / audio / reports
                    |
                    v
              Kafka message topics
                    |
                    v
            Spark joins and cleans data
                    |
                    v
             ML models and rules
                    |
                    v
           route and dispatch decision
                    |
                    v
       SQLite history + WebSocket dashboard
```

### Simple meanings

- **Kafka:** a reliable shared inbox. Each data source puts messages in its own named queue called a topic.
- **Docker:** a way to run an application, such as Kafka, inside a repeatable container instead of manually installing every part.
- **Spark:** a tool for processing large or continuous data streams, especially when many machines may be involved.
- **ML model:** a saved mathematical pattern learned from example data. It gives a prediction, not a fact.
- **API:** a set of URLs that lets one program ask another program for data or an action.
- **WebSocket:** a permanent connection that lets the backend push updates to the browser immediately.
- **Dijkstra:** an algorithm that finds the cheapest route through a network. In this project, “cheap” means lower estimated travel time.

## What you can run now

1. Run `START_SYSTEM.bat` to boot native Apache Kafka 4.1.2 KRaft, PySpark 4.3.0 Structured Streaming, FastAPI (:8000), and the React dashboard (:5173).
2. The backend loads 4 saved ML/DL models, the Central Delhi OSM road graph, SQLite history, YOLOv8n CCTV analysis, and live Open-Meteo weather.
3. The browser connects via WebSocket (`/ws/telemetry`) to show incidents, ambulance dispatch routes, bypass diversions, green-wave intersection signals, Kafka/Spark offsets, and the Tab 04 Video AI & YOLO Inspector.
4. A citizen SOS form submits typed text to the OOV-guarded NLP classifier, saves an incident, and computes a dynamic Dijkstra route.

Read the current verified build notes before making claims: [CURRENT_BUILD_STATUS.md](CURRENT_BUILD_STATUS.md).

## Learn and build in this order

1. Run the frontend and backend.
2. Understand the available data and make a small clean sample.
3. Run YOLO on a few videos; learn what it detects and what it cannot detect.
4. Follow one event from the backend to the dashboard through WebSocket.
5. Learn Kafka in a tiny example with one producer and one consumer.
6. Connect a real Kafka consumer to the backend.
7. Learn severity prediction, road graphs, and routing separately.
8. Add Spark only after Kafka is truly working.
9. Add more sources one by one and test each connection.

## Definition of done for every step

Do not call a feature complete just because a file exists. It is complete when you can:

- run it with one documented command;
- show its input and output;
- test one normal case and one failure case;
- explain its limitation in plain words; and
- show where its output reaches the next component or the dashboard.

## Suggested folder map

| Folder | What it contains |
| --- | --- |
| `src/` | React browser dashboard |
| `backend/` | FastAPI server, database, routing, WebSocket loop |
| `cctv/` | recorded-video and YOLO code |
| `data/` | processed samples, graph, and data-preparation scripts |
| `ml/` | model-training scripts and saved models |
| `kafka/` | Native Windows KRaft config & launcher (`run_local_kafka.py`), Docker Compose |
| `spark/` | PySpark 4.3.0 Structured Streaming 4-stream join & `VectorAssembler` job |
| `docs/` | Consolidated build status, pipeline setup, and Phase 0–14 curriculum |
| `All datasets/` | original datasets; do not edit raw copies |

Next: read `01_PHASE_0_FOUNDATIONS_AND_ARCHITECTURE.md`.
