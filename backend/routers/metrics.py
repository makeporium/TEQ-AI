"""
Telemetry Metrics, Corridor Forecasts & Kafka Topic Inspector Router
"""

from fastapi import APIRouter, Query
from backend.kafka_consumer import stream_engine
from backend.weather_service import weather_service
from backend.kafka_bridge import kafka_bridge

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
        "metrics": stream_engine.stream_metrics,
        "kafka_bridge": {
            "enabled": kafka_bridge.enabled,
            "connected": kafka_bridge.connected,
            "bootstrap_servers": kafka_bridge.bootstrap_servers,
            "messages_published": kafka_bridge.messages_published,
            "messages_consumed": kafka_bridge.messages_consumed,
            "topic_offsets": kafka_bridge.topic_offsets,
            "last_error": kafka_bridge.last_error,
        },
        "corridor_delays": stream_engine.corridor_delays,
        "prediction_curve": stream_engine.prediction_curve,
    }


@router.get("/kafka/latest-payload")
async def get_kafka_payload(topic: str = Query("cctv-events")):
    payload = stream_engine.latest_kafka_payloads.get(topic, {
        "topic": topic,
        "status": "no_messages_yet",
        "partition": None,
        "offset": None
    })
    return payload
