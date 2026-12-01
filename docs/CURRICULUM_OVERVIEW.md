# CityPulse Full Work - Start Here

This folder is a simple, step-by-step record of the CityPulse BDA project. Read this file first. You do not need to know Kafka, Docker, Spark, machine learning, or routing before you start.

## 1. What is this project?

CityPulse is a city emergency-response prototype. It tries to help a control room answer three questions quickly:

1. Did something dangerous happen on a road?
2. How serious might it be?
3. Which ambulance should be sent, and what route should it follow?

The dashboard shows incidents, ambulances, weather, camera output, and a suggested route on a Delhi map.

## 2. What does the BDA project ask us to demonstrate?

Big Data Analytics is not only about making a good-looking dashboard. The project goal is to show how many kinds of city data can be collected, combined, analysed, and turned into a useful decision.

Our target system has six kinds of input:

- CCTV/video observations
- ambulance GPS locations
- weather readings
- road-speed sensor readings
- audio events such as sirens or crashes
- accident/citizen-report data

The intended flow is:

```text
data sources -> Kafka -> Spark -> ML models -> routing/decision -> database -> WebSocket -> React dashboard
```

In simple words: data arrives, Kafka keeps it organised, Spark combines it, models make predictions, the routing code suggests a response, and the dashboard shows the result.

## 3. What is real today, and what is still a prototype?

| Part | Status today | Meaning |
| --- | --- | --- |
| React dashboard | Working | The web interface builds and reads WebSocket data. Some panels still use fixed display values. |
| FastAPI backend | Working | Local API and WebSocket server run at port 8000. |
| SQLite database | Working | Incidents and dispatches are saved locally. |
| Recorded CCTV + YOLO | Working in a limited way | YOLO finds vehicles in saved videos and writes an annotated image. It does not prove a crash. |
| Live weather | Working when internet is available | Open-Meteo supplies Delhi weather. |
| Saved ML files | Working | The backend loads and calls four saved model files. Their datasets and limits must be stated honestly. |
| Delhi road graph + Dijkstra | Working locally | Cached Central Delhi OSMnx graph (`6,792` nodes, `16,650` edges) computes ETA-based dispatch and `35×` bypass diversions using LSTM speeds. |
| Kafka | Working natively (`:9092`) | Native Apache Kafka `4.1.2` KRaft broker (`kafka/run_local_kafka.py`) produces and consumes all 6 topics with partition/offset metadata. |
| Spark | Working natively (`4.3.0`) | PySpark joins 4 topics via `citypulse-winfs.jar` on JDK 24 and emits 8-feature vectors onto `fused-events` every 3 seconds. |
| Audio and road sensors | Simulated | Synchronized simulator telemetry streams feed Kafka/Spark alongside real weather and recorded CCTV. |

Read [CURRENT_BUILD_STATUS.md](CURRENT_BUILD_STATUS.md) and [GENUINE_PIPELINE_SETUP.md](GENUINE_PIPELINE_SETUP.md) for verified commands and evidence.

## 4. How to use this folder

Read the files in numerical order. Every file answers four beginner questions:

1. What problem does this part solve?
2. What do the important words mean in simple language?
3. What exists in this repository now?
4. What should I build or test next?

| Read this file | Learn this |
| --- | --- |
| `00_ORIENTATION_AND_SYLLABUS.md` | project purpose, BDA requirements, setup, and the build order |
| `01` and `02` | architecture and safe handling of the datasets |
| `03` and `04` | what YOLO can do and how to test an accident rule honestly |
| `05` | backend API and live browser updates |
| `06` | Native Apache Kafka 4.1.2 KRaft & streaming topics |
| `07` | severity prediction with table data |
| `08` | road graphs and Dijkstra routing |
| `09` | traffic forecasting and why synthetic data is limited |
| `10` | Spark and stream processing |
| `11` to `14` | combining sources, testing, SOS reports, and frontend integration |
| `15` | final report and viva preparation |

## 5. The first thing to do on a new computer

Open PowerShell in the project folder and run:

```powershell
python -m pip install -r requirements.txt
npm install
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open a second PowerShell window in the same folder and run:

```powershell
npm run dev
```

Then open the URL shown by Vite, normally `http://localhost:5173`.

If the frontend connects, its header should show a connected backend state. If it does not, first open `http://127.0.0.1:8000/api/health`. That tells you whether the backend started.

## 6. Honest demo rules

- Say **recorded-video replay** for CCTV, not live city cameras.
- Say **simulated ambulance GPS, loop speeds, and acoustic dB telemetry** until real hardware feeds exist.
- Show **live Kafka KRaft + PySpark `fused-events` offsets** cleanly via `/api/health` and Tab 02.
- Say **heuristic possible collision** for overlapping YOLO vehicle boxes.
- Say **synthetic traffic-speed training data** for the current LSTM.
- Never quote a metric unless a script and result file can reproduce it.

That is not a weakness. It shows that you understand the difference between a working prototype, a simulation, and a production system.
