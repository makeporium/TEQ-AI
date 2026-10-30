# Module 01: Foundations, Toolchains & Architecture (Phase 0)

> *"Before you build a 100-story skyscraper, you must pour bedrock concrete. If your foundation is cracked, your distributed system will collapse under load."*

---

## 1. System Architectures: Monolith vs. Microservices vs. Event-Driven (EDA)

When building a smart city emergency response system like **TEQ (*That Escalated Quickly*)**, your architectural choice dictates whether the system survives a high-concurrency disaster or crashes immediately.

```
Traditional Monolith (Fails under city-wide load):
[ CCTV Video Ingest ] -> [ Crash Detector ] -> [ Map Router ] -> [ Database ] -> [ Web Client ]
(If Video Ingest runs out of memory, the Entire System crashes. Ambulances cannot be routed.)

Event-Driven Architecture (TEQ Design):
[ CCTV Camera ]    ---> (Kafka Topic: video-raw)   ---> [ YOLO Worker ]
[ Ambulance GPS ]  ---> (Kafka Topic: gps-telemetry) ---> [ Dijkstra Engine ] ---> (Kafka: actions) ---> [ WebSockets ] ---> [ React UI ]
[ Weather Sensor ] ---> (Kafka Topic: weather-data) ---> [ Risk Assessor ]
(All components are decoupled. If video worker crashes, GPS and Routing continue unimpeded.)
```

### A. The Monolithic Architecture
* **How it works:** All logic (video processing, map calculations, API endpoints, database writes) lives in a single codebase and runs in a single process.
* **Why it fails here:** Video processing is CPU/GPU intensive. If an accident video spikes CPU usage to 100%, the API server freezes, HTTP requests time out, and dispatchers cannot see the dashboard.

### B. The Event-Driven Architecture (EDA) — The TEQ Choice
* **How it works:** Services do not call each other directly via synchronous REST APIs. Instead, components produce **Events** (e.g., `CarCrashDetected`, `AmbulanceLocationUpdated`) onto an immutable message log (Apache Kafka). Other services consume these events asynchronously.
* **Why it is superior:**
  1. **Decoupling:** The video ingestion service does not know or care that a React dashboard exists.
  2. **Backpressure Buffering:** If the ML model takes 200ms to process a frame but cameras produce 30 frames/sec, Kafka buffers the frames on disk without dropping them or crashing the server.
  3. **Fault Tolerance:** If the routing engine crashes, the events wait safely in Kafka until the router restarts and picks up where it left off.

---

## 2. Runtimes: Node.js vs. Python

In TEQ, we use **Node.js** for the frontend development server and **Python 3.12** for the backend, streaming, and machine learning pipelines. Why?

| Metric | Node.js (V8 Engine) | Python (CPython 3.12) |
| :--- | :--- | :--- |
| **Primary Strength** | Asynchronous I/O, High Concurrent Network Connections | Mathematical computing, Tensor manipulation, ML Ecosystem |
| **Concurrency Model** | Single-threaded Event Loop (`libuv`) | Multi-threaded with GIL (Global Interpreter Lock), Multi-processing |
| **Best Used For** | Web servers, Real-time WebSockets, UI build toolchains | PyTorch, Ultralytics YOLO, PySpark, Scikit-learn, NetworkX |
| **Heavy Computation** | Blocks the event loop unless offloaded to worker threads | Offloaded to C/C++/CUDA extensions (NumPy, PyTorch, OpenCV) |

### Why Python dominates Data & AI
Python itself is relatively slow, but its libraries (NumPy, OpenCV, PyTorch) are written in **C, C++, and CUDA**. When you run:
```python
import numpy as np
arr = np.dot(matrix_a, matrix_b)
```
Python is merely a high-level conductor directing compiled C/BLAS machine code running directly on the CPU registers or GPU cores.

---

## 3. Frontend Architecture: React 19 + Tailwind CSS + Leaflet + Vite

### A. Why Vite over Create-React-App (CRA)?
Old tools (like Webpack / CRA) bundle your entire application into a massive JavaScript file before serving it. For large projects, cold startup took 45+ seconds.
**Vite** leverages native **ES Modules (ESM)** in modern browsers:
- It serves source files over native ESM without bundling during development.
- When you edit a component, Vite uses **Hot Module Replacement (HMR)** to update only that specific module in ~50ms.
- For production, it uses **Rollup** to generate optimized, tree-shaken chunks.

### B. Understanding the "Mock Engine" Trap vs. Real Telemetry
Currently, in [src/services/mockEngine.js](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/src/services/mockEngine.js):
```javascript
// This is what the prototype currently does:
setInterval(() => {
  const mockIncident = {
    id: `INC-${Math.floor(Math.random() * 9000) + 1000}`,
    severity: Math.random() > 0.7 ? "CRITICAL" : "MODERATE",
    lat: 28.6139 + (Math.random() - 0.5) * 0.08,
    lng: 77.2090 + (Math.random() - 0.5) * 0.08,
  };
  dispatchToState(mockIncident);
}, 3000);
```

#### Why did we build this first?
In professional software engineering, you build a **Walking Skeleton** or frontend prototype first. It allows you to:
1. Validate the UI/UX layout with stakeholders before spending months on distributed backend infrastructure.
2. Establish the exact JSON data contracts that the backend must produce.

#### The Bridge to Reality
In Phase 4, we replace `mockEngine.js` with a native WebSocket hook:
```javascript
// The real production replacement:
useEffect(() => {
  const ws = new WebSocket("ws://localhost:8000/ws/live-telemetry");
  ws.onmessage = (event) => {
    const realIncident = JSON.parse(event.data);
    dispatchToState(realIncident);
  };
  return () => ws.close();
}, []);
```
The UI doesn't know or care whether the data came from `Math.random()` or an actual YOLO detection pipeline via Kafka — because the **JSON schema contract** is identical!

---

## 4. Environment Hygiene & Git Secrets for Big Data

### A. The 100MB GitHub Wall
GitHub has a hard file size limit:
- **Warning:** Any file > 50 MB triggers a push warning.
- **Hard Rejection:** Any file > **100 MB** causes `git push` to abort with a fatal error.

Your raw datasets:
- `large_file.csv` is **3.05 GB** (30x the limit!).
- `part1.csv` is **972 MB** (10x the limit!).
- `All datasets/CCTV/` contains video files up to **905 MB** each!

If you run `git add .` and commit these, your git history becomes permanently bloated, and you will not be able to push to GitHub without complex history-rewriting tools (`git filter-repo`).

### B. Professional `.gitignore` Rules
Your [.gitignore](file:///c:/Users/astro/Desktop/College%20Ayush/BDA/CityPulse/.gitignore) must strictly exclude:
```gitignore
# Big Data & Raw Datasets
All datasets/
*.csv
*.mp4
*.xml
*.parquet

# Python Machine Learning Artifacts
*.joblib
*.pkl
*.pt
*.onnx
__pycache__/
.venv/

# Environment Secrets
.env
.env.local
```

### C. The `.env.example` Pattern
Never commit credentials, database passwords, or secret API keys to Git.
1. Create a template file called `.env.example`:
```env
KAFKA_BROKER_URL=localhost:9092
FASTAPI_PORT=8000
DATABASE_URL=postgresql://user:password@localhost:5432/citypulse
WEATHER_API_KEY=YOUR_OPENWEATHER_API_KEY_HERE
```
2. Each developer copies this to `.env` (which is in `.gitignore`) and fills in their local values.

---

## 5. Viva / Interview Questions on Foundations & Architecture

### Q1: "Why did you use an Event-Driven Architecture with Kafka instead of direct REST API calls between microservices?"
> **Master Answer:**  
> "In an emergency response system, services have wildly different processing latencies. Computer vision inference on CCTV takes 50–100ms per frame, while GPS tracking updates every second, and Dijkstra routing takes 5ms. If we used synchronous REST APIs (HTTP POST), a slow CV worker would block the network thread of upstream services. Furthermore, if the routing service crashed during a traffic surge, all incoming accident reports would be lost with HTTP 500 errors. With an Event-Driven Architecture powered by Kafka, all data streams are decoupled, buffered durably on disk, and backpressure is handled automatically."

### Q2: "What is the difference between Node.js concurrency and Python concurrency?"
> **Master Answer:**  
> "Node.js uses a single-threaded event loop powered by `libuv` that utilizes non-blocking I/O multiplexing (like epoll on Linux). It is exceptional for handling thousands of concurrent WebSocket connections with low memory overhead. Python (CPython) has a Global Interpreter Lock (GIL) that prevents multiple native threads from executing Python bytecode simultaneously. However, Python excels in data science and AI because libraries like NumPy, PyTorch, and OpenCV release the GIL and execute heavy matrix computations in optimized C/C++ or CUDA on the GPU."

### Q3: "What is Hot Module Replacement (HMR) in Vite?"
> **Master Answer:**  
> "HMR is a mechanism where Vite injects updated modules directly into the running browser application without reloading the entire page. It works over WebSockets: when a file is saved on disk, Vite analyzes the module dependency graph, compiles only the modified file into an ES Module, and pushes the diff to the browser client, preserving application state."
