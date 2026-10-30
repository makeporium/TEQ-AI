"""
Telemetry Metrics & Kafka Topic Inspector Router
"""

from fastapi import APIRouter, Query
from backend.kafka_consumer import stream_engine
from backend.weather_service import weather_service

router = APIRouter(prefix="/api", tags=["metrics"])

@router.get("/weather/current")
async def get_current_weather():
    """Returns real-time atmospheric readings for Delhi."""
    return {
        "status": "success",
        "source": "Open-Meteo Live API",
        "city": "New Delhi, India",
        "weather": weather_service.get_current_weather()
    }

@router.get("/stream-metrics")
async def get_stream_metrics():
    return {
        "status": "success",
        "metrics": stream_engine.stream_metrics
    }

@router.get("/kafka/latest-payload")
async def get_kafka_payload(topic: str = Query("cctv-events")):
    payload = stream_engine.latest_kafka_payloads.get(topic, {
        "topic": topic,
        "status": "no_messages_yet",
        "partition": 0,
        "offset": 0
    })
    return payload
