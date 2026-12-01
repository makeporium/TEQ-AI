# TEQ (That Escalated Quickly) — See it. Understand it. Respond before it spreads.

TEQ CityPulse is a multi-modal urban-emergency operations prototype centered on New Delhi. It connects recorded CCTV replay (**YOLOv8n** with class-agnostic NMS and pairwise IoU inspection), live **Open-Meteo** weather, and synchronized simulator telemetry (**corridor speeds**, **acoustic dB**, **ambulance GPS**) through **Apache Kafka `4.1.2` (KRaft)** and **PySpark `4.3.0` Structured Streaming**, scored by 4 trained ML/DL models, routed via **OpenStreetMap Dijkstra**, persisted in **SQLite**, and visualized over **WebSockets** in a 4-tab **React 19** dashboard.

---

## Documentation (`docs/`)

All verified project documentation and study modules live inside [`docs/`](docs/):

- **Current verified system status**: [`docs/CURRENT_BUILD_STATUS.md`](docs/CURRENT_BUILD_STATUS.md)
- **Native Windows Kafka & Spark setup**: [`docs/GENUINE_PIPELINE_SETUP.md`](docs/GENUINE_PIPELINE_SETUP.md)
- **Step-by-step curriculum overview**: [`docs/CURRICULUM_OVERVIEW.md`](docs/CURRICULUM_OVERVIEW.md) and [`docs/00_ORIENTATION_AND_SYLLABUS.md`](docs/00_ORIENTATION_AND_SYLLABUS.md)

---

## Running the Full Stack (Windows)

```powershell
# Launch Kafka 4.1.2 KRaft, PySpark 4.3.0 Streaming, FastAPI (:8000), and Vite (:5173)
.\START_SYSTEM.bat
```

Or run frontend checks directly:

```bash
npm install
npm run lint
npm run build
```

