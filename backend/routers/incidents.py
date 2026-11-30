"""
Incidents, Citizen SOS & Event Log Router
"""

from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field
from backend.kafka_consumer import stream_engine
from backend.database import get_recent_incidents, get_dispatch_history

router = APIRouter(prefix="/api", tags=["incidents"])


class CitizenReportRequest(BaseModel):
    text: str = Field(..., description="Bystander text description of the emergency")
    road: Optional[str] = Field(None, description="Reported road or landmark name")
    lat: Optional[float] = Field(None, description="Latitude coordinates")
    lng: Optional[float] = Field(None, description="Longitude coordinates")
    auto_dispatch: Optional[bool] = Field(True, description="Automatically dispatch nearest ambulance via Dijkstra")


class HospitalNotifyRequest(BaseModel):
    hospital_name: str = "AIIMS Trauma Centre"


@router.post("/incidents/report")
async def report_citizen_incident(req: CitizenReportRequest):
    """
    Ingests citizen emergency report, runs live NLP classification,
    evaluates environmental severity, persists to SQLite, and triggers ambulance dispatch.
    """
    return stream_engine.inject_citizen_report(
        text=req.text,
        road=req.road,
        lat=req.lat,
        lng=req.lng,
        auto_dispatch=req.auto_dispatch if req.auto_dispatch is not None else True
    )


@router.post("/incidents/{incident_id}/notify-hospital")
async def notify_hospital_bay(incident_id: str, req: HospitalNotifyRequest):
    return stream_engine.notify_hospital(incident_id, req.hospital_name)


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
