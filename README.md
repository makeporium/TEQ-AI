# TEQ (That Escalated Quickly) — See it. Understand it. Respond before it spreads.

TEQ is a local urban-emergency-response prototype and learning project. The working prototype uses recorded CCTV replay, live weather, saved ML artefacts, a cached Delhi road graph, SQLite, FastAPI/WebSockets, and a React dashboard. Kafka and Spark starter code are included but are not yet connected to the running dashboard; some streams remain simulated.

---

## Quick Navigation

- **Start here, in simple language**: See [full WORK/README.md](full%20WORK/README.md).
- **Implementation audit and known limits**: See [IMPLEMENTATION_AUDIT_2026-11-16.md](IMPLEMENTATION_AUDIT_2026-11-16.md).
- **Current build status**: See [CURRENT_BUILD_STATUS.md](CURRENT_BUILD_STATUS.md).
- **Kafka and Spark activation guide**: See [GENUINE_PIPELINE_SETUP.md](GENUINE_PIPELINE_SETUP.md).
- **Tech Stack**: React 19, Tailwind CSS v4, Leaflet, Remix Icons (`react-icons/ri`), Tabler Icons (`react-icons/tb`).
- **Target backend pipeline**: Apache Kafka, Apache Spark Structured Streaming, PyTorch/XGBoost/scikit-learn, OSMnx + NetworkX, FastAPI.

---

## Running the Frontend Command Center

```bash
# Install dependencies
npm install

# Start development server
npm run dev

# Build production bundle
npm run build
```

