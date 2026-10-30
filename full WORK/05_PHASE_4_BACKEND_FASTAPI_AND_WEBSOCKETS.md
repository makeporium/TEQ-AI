# Module 05: Backend Engineering, FastAPI & WebSockets (Phase 4)

> *"In real-time systems, polling an HTTP REST endpoint every 500ms is an anti-pattern. If you want zero-latency telemetry in your dashboard, you need a full-duplex persistent bidirectional socket."*

---

## 1. Network Protocols: HTTP REST vs. WebSockets vs. SSE vs. gRPC

Why can't we just use standard `fetch('http://localhost:8000/api/incidents')` in React?

```
HTTP Polling (Inefficient & Slow):
React Client ---- [ HTTP GET /incidents ] ----> FastAPI (Server: "No new accidents.")
React Client ---- [ HTTP GET /incidents ] ----> FastAPI (Server: "No new accidents.")
React Client ---- [ HTTP GET /incidents ] ----> FastAPI (Server: "Accident detected!")
* Disadvantages: 
  - Massive network header overhead (every request sends 800 bytes of headers for 10 bytes of data).
  - High latency (if an accident occurs 1ms after a poll, the UI waits 500ms for the next poll).
  - High CPU usage on the server.

WebSockets (Full-Duplex Persistent Channel - TEQ Choice):
React Client <============== [ WebSocket Handshake ] ==============> FastAPI Server
                 (Connection stays open permanently!)
React Client <----------- [ PUSH: Accident Detected! ] ------------- FastAPI Server (Instant: 2ms latency!)
React Client <----------- [ PUSH: Ambulance Moved ]   ------------- FastAPI Server (Instant!)
```

### Comparison Matrix:

| Protocol | Direction | Latency | Header Overhead | Best Used For |
| :--- | :--- | :--- | :--- | :--- |
| **HTTP REST** | Request / Response (Half-Duplex) | High (100–300ms) | Large (~1 KB per request) | CRUD operations, user login, initial page load |
| **WebSockets** | Bidirectional (Full-Duplex) | Sub-millisecond (1–5ms) | Minimal (2–10 bytes framing) | Live telemetry, chat, emergency alerts, map markers |
| **Server-Sent Events (SSE)** | Server-to-Client only | Low (5–15ms) | Low | Stock tickers, simple notifications (no client response) |
| **gRPC** | Bidirectional (HTTP/2 binary) | Ultra-low (0.5–2ms) | Tiny (Protobuf binary) | High-speed microservice-to-microservice communication |

---

## 2. Python Concurrency: WSGI vs. ASGI & The Asyncio Event Loop

### A. The Old Way: WSGI (Flask / Django)
In a WSGI server (like Flask or Gunicorn):
- Each incoming HTTP request is assigned a dedicated operating system thread.
- If you have 500 connected ambulances and dispatchers waiting on long-polling connections, you need **500 active OS threads**.
- 500 threads consume ~1 GB of RAM just for thread stack space, and the CPU spends all its time performing **context switches**.

### B. The Modern Way: ASGI (FastAPI / Uvicorn)
**ASGI (Asynchronous Server Gateway Interface)** runs on a single thread using the **Python `asyncio` Event Loop**:

```
[ Python Asyncio Event Loop ]
      |
      +---> Task A: Waiting for Kafka message? (Paused, yields control)
      +---> Task B: Reading WebSocket packet from Dispatcher 1? (Active! Runs for 0.1ms)
      +---> Task C: Writing JSON to Dispatcher 2? (Active! Runs for 0.1ms)
```
Because the thread never blocks during network I/O, a single FastAPI process can effortlessly maintain **10,000+ simultaneous WebSocket connections** using less than 80 MB of RAM!

---

## 3. Data Contracts: Pydantic Validation Schemas

In distributed systems, **bad data will crash your frontend**. If a producer sends `{"severity": null}` and your React code does `incident.severity.toUpperCase()`, the entire browser tab crashes with a white screen of death.

**Pydantic** enforces strict data contracts at the backend boundary:

```python
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class IncidentTelemetry(BaseModel):
    event_id: str
    event_type: str = "COLLISION_ALERT"
    timestamp: datetime
    location: dict = Field(..., description="Latitude and Longitude of incident")
    severity: str = Field(..., pattern="^(LOW|MODERATE|HIGH|CRITICAL)$")
    confidence: float = Field(..., ge=0.0, le=1.0)
    vehicles_involved: int = Field(default=1, ge=1)
    recommended_action: str
```
If an upstream service sends `confidence: 1.5` or `severity: "SUPER_BAD"`, Pydantic immediately rejects it with a clear `ValidationError` before it ever reaches your business logic or dashboard.

---

## 4. Complete Code: The FastAPI Real-Time WebSocket Server

Here is the complete backend file you can save in `backend/main.py`:

```python
# backend/main.py
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import asyncio
import json
from datetime import datetime
import uvicorn

app = FastAPI(title="TEQ Live Telemetry Gateway")

# Enable CORS for React dev server (http://localhost:5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory Connection Manager to broadcast events to all open browser tabs
class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"[+] Client connected. Total clients: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        print(f"[-] Client disconnected. Total clients: {len(self.active_connections)}")

    async def broadcast_json(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except Exception as e:
                print(f"[!] Error sending to client: {e}")

manager = ConnectionManager()

@app.get("/")
def read_root():
    return {"status": "ONLINE", "system": "TEQ Emergency Response Gateway"}

@app.websocket("/ws/telemetry")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection open; receive any dispatcher client messages
            data = await websocket.receive_text()
            print(f"[Client Message]: {data}")
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# Background task simulating incident production (later fed by real Kafka)
async def incident_stream_worker():
    await asyncio.sleep(2)
    sample_incidents = [
        {"id": "INC-8102", "type": "T-BONE_CRASH", "lat": 28.6139, "lng": 77.2090, "severity": "CRITICAL", "cam": "CAM-104"},
        {"id": "INC-8103", "type": "REAR_END_COLLISION", "lat": 28.6289, "lng": 77.2180, "severity": "HIGH", "cam": "CAM-108"},
        {"id": "INC-8104", "type": "VEHICLE_BREAKDOWN", "lat": 28.5980, "lng": 77.1950, "severity": "MODERATE", "cam": "CAM-112"}
    ]
    idx = 0
    while True:
        await asyncio.sleep(5) # Push every 5 seconds
        if manager.active_connections:
            inc = sample_incidents[idx % len(sample_incidents)]
            payload = {
                "event_id": inc["id"],
                "event_type": "EMERGENCY_INCIDENT",
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "lat": inc["lat"],
                "lng": inc["lng"],
                "severity": inc["severity"],
                "camera_id": inc["cam"],
                "recommended_action": "DISPATCH_NEAREST_AMBULANCE"
            }
            print(f"[*] Broadcasting live incident: {inc['id']}")
            await manager.broadcast_json(payload)
            idx += 1

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(incident_stream_worker())

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
```

---

## 5. Connecting React to FastAPI via WebSockets

In your React frontend, replace the mock interval with this resilient WebSocket hook:

```javascript
// src/hooks/useRealTelemetry.js
import { useState, useEffect } from 'react';

export function useRealTelemetry() {
  const [incidents, setIncidents] = useState([]);
  const [isConnected, setIsConnected] = useState(false);

  useEffect(() => {
    let ws = null;
    let reconnectTimer = null;

    function connect() {
      ws = new WebSocket('ws://localhost:8000/ws/telemetry');

      ws.onopen = () => {
        console.log('[WebSocket] Connected to TEQ Backend');
        setIsConnected(true);
      };

      ws.onmessage = (event) => {
        const payload = JSON.parse(event.data);
        console.log('[WebSocket Message Received]:', payload);
        setIncidents((prev) => [payload, ...prev.slice(0, 49)]); // Keep last 50
      };

      ws.onclose = () => {
        console.log('[WebSocket] Disconnected. Reconnecting in 3s...');
        setIsConnected(false);
        reconnectTimer = setTimeout(connect, 3000); // Automatic reconnection
      };

      ws.onerror = (err) => {
        console.error('[WebSocket Error]:', err);
        ws.close();
      };
    }

    connect();

    return () => {
      if (ws) ws.close();
      if (reconnectTimer) clearTimeout(reconnectTimer);
    };
  }, []);

  return { incidents, isConnected };
}
```

---

## 6. Viva / Interview Questions on Backend & WebSockets

### Q1: "Why did you choose FastAPI over Flask or Django for this system?"
> **Master Answer:**  
> "FastAPI is built natively on the ASGI standard and `uvicorn`, leveraging Python's `asyncio` event loop. Unlike Flask (which is WSGI and thread-per-request), FastAPI handles thousands of concurrent long-lived WebSocket connections asynchronously on a single process thread with minimal RAM usage. Additionally, FastAPI utilizes Pydantic for high-performance data validation with automatic JSON schema generation, guaranteeing data integrity at the API boundary."

### Q2: "What happens if 100 browser tabs connect to your WebSocket server? How does memory scale?"
> **Master Answer:**  
> "In an ASGI server, each open WebSocket connection is simply a lightweight Python coroutine suspended on an epoll socket descriptor. It consumes approximately 30 to 50 KB of memory per connection. 100 connected browser tabs consume less than 5 MB of total RAM. If we had used a multi-threaded WSGI server, 100 connections would require 100 operating system threads, consuming over 200 MB of RAM in thread stacks and causing significant context-switching latency."
