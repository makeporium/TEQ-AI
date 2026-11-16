"""
TEQ CityPulse - Real-Time Autonomous City Operations Backend
FastAPI server connecting:
- 4x Real Trained ML Models (Random Forest, XGBoost, PyTorch LSTM, TF-IDF NLP)
- Real Dynamic Dijkstra Road Router (OSMnx Delhi Network)
- Real-Time Streaming Ingestion Engine
- WebSockets for Sub-Second Browser Dashboard Updates
"""

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from backend.database import init_db
from backend.websocket_manager import ws_manager
from backend.kafka_consumer import stream_engine
from backend.ml_inference import ml_engine
from backend.kafka_bridge import kafka_bridge
from backend.routers import incidents, dispatch, metrics, cctv

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize SQLite database and start streaming engine
    init_db()
    print("[*] Starting CityPulse Real-Time Telemetry Background Engine...")
    stream_task = asyncio.create_task(stream_engine.start())
    kafka_task = asyncio.create_task(kafka_bridge.consume(stream_engine.ingest_kafka_event))
    yield
    # Shutdown
    stream_engine.is_running = False
    stream_task.cancel()
    kafka_bridge.stop()
    kafka_task.cancel()
    print("[*] CityPulse Stream Engine shut down cleanly.")

app = FastAPI(
    title="TEQ CityPulse Autonomous City Operations API",
    description="Multi-Modal Streaming, Machine Learning Inference & Dynamic Dijkstra Dispatch Engine",
    version="2.0.0",
    lifespan=lifespan
)

# CORS setup for Vite frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount REST Routers
app.include_router(incidents.router)
app.include_router(dispatch.router)
app.include_router(metrics.router)
app.include_router(cctv.router)

@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "system": "TEQ CityPulse Real Backend",
        "models_loaded": {
            "model_1_random_forest": hasattr(ml_engine, "rf_model"),
            "model_2_xgboost": hasattr(ml_engine, "xgb_model"),
            "model_3_pytorch_lstm": hasattr(ml_engine, "lstm_model"),
            "model_4_tfidf_nlp": hasattr(ml_engine, "nlp_model")
        },
        "stream_mode": stream_engine.stream_metrics["stream_mode"],
        "kafka_connected": kafka_bridge.connected,
        "spark_connected": stream_engine.stream_metrics["spark_connected"],
        "active_websocket_connections": len(ws_manager.active_connections)
    }

@app.websocket("/ws/telemetry")
async def websocket_telemetry_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    # Immediately send initial full snapshot to the newly connected browser tab
    initial_payload = {
        'type': 'INITIAL_STATE',
        'ambulances': stream_engine.ambulances,
        'incidents': stream_engine.incidents,
        'events': stream_engine.events_log,
        'metrics': stream_engine.stream_metrics
    }
    await websocket.send_json(initial_payload)

    try:
        while True:
            # Keep socket open and listen for any client messages/heartbeats
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=False)
