# Phase 4 - Backend, API, Database, and WebSocket

## What the backend is

The backend is the Python program behind the dashboard. It receives requests, runs Python code, saves data, and sends updates to the browser.

## What the important tools do

- **FastAPI:** creates API URLs in Python.
- **SQLite:** a small file-based database. It keeps incidents after the server restarts.
- **WebSocket:** keeps one connection open, so the backend can push new state to React.

## What exists now

- `backend/main.py` starts FastAPI.
- `backend/database.py` stores incidents and dispatches.
- `backend/websocket_manager.py` sends snapshots to connected browsers.
- `backend/routers/` contains health, incident, dispatch, weather, metrics, and CCTV endpoints.

## Run it

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs`. This page lets you see and test every API endpoint.

## Current limitation

The stream loop creates many events from simulated values. It must eventually consume validated source events instead.

Next: `06_PHASE_5_APACHE_KAFKA_INTERNALS_DEEP_DIVE.md`.
