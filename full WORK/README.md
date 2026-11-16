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
| Delhi road graph + Dijkstra | Working in a limited way | A cached map graph is used to calculate a route. Fleet selection and traffic forecasting are incomplete. |
| Kafka | Planned/starter code | A Docker file and producer exist, but the running backend does not consume Kafka messages yet. |
| Spark | Planned/starter code | A Spark job exists, but it is not part of the running dashboard pipeline. |
| Audio and road sensors | Simulated | No real audio classifier or live traffic-sensor feed is connected. |

Read [IMPLEMENTATION_AUDIT_2026-11-16.md](../IMPLEMENTATION_AUDIT_2026-11-16.md) for exact evidence and bugs found during the audit.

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
| `06` | Kafka and Docker from zero |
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
- Say **simulated ambulance GPS** until real GPS data exists.
- Say **starter Kafka/Spark code** until broker messages reach the dashboard.
- Say **heuristic possible collision** for overlapping YOLO vehicle boxes.
- Say **synthetic traffic-speed training data** for the current LSTM.
- Never quote a metric unless a script and result file can reproduce it.

That is not a weakness. It shows that you understand the difference between a working prototype, a simulation, and a production system.
