"""
Incidents & Event Log Router
"""

from fastapi import APIRouter
from backend.kafka_consumer import stream_engine
from backend.database import get_recent_incidents, get_dispatch_history

router = APIRouter(prefix="/api", tags=["incidents"])

@router.get("/incidents")
async def get_incidents():
    return {
        "status": "success",
        "count": len(stream_engine.incidents),
        "data": stream_engine.incidents
    }

@router.get("/incidents/history")
async def get_incident_history(limit: int = 50):
    """Returns persistent incident records from SQLite database."""
    records = get_recent_incidents(limit)
    return {
        "status": "success",
        "source": "sqlite_database",
        "count": len(records),
        "data": records
    }

@router.get("/dispatches/history")
async def get_dispatches_history(limit: int = 50):
    """Returns persistent emergency dispatch records from SQLite database."""
    records = get_dispatch_history(limit)
    return {
        "status": "success",
        "source": "sqlite_database",
        "count": len(records),
        "data": records
    }

@router.get("/events")
async def get_events():
    return {
        "status": "success",
        "count": len(stream_engine.events_log),
        "data": stream_engine.events_log
    }
