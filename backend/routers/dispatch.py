"""
Dispatch, Civilian Diversion & Intersection Preemption Router
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional
from backend.kafka_consumer import stream_engine

router = APIRouter(prefix="/api", tags=["dispatch"])


class DispatchRequest(BaseModel):
    ambulance_id: str = "AMB-01"
    incident_id: str = "INC-0101"
    dest_lat: float = 28.6129
    dest_lng: float = 77.2295


class DiversionRequest(BaseModel):
    incident_id: Optional[str] = None


@router.post("/dispatch")
async def dispatch_unit(req: DispatchRequest):
    result = stream_engine.dispatch_ambulance(
        ambulance_id=req.ambulance_id,
        incident_id=req.incident_id,
        dest_lat=req.dest_lat,
        dest_lng=req.dest_lng
    )
    return {
        "status": "dispatched",
        "data": result
    }


@router.post("/diversion")
async def trigger_diversion(req: DiversionRequest):
    """Computes genuine OSM Dijkstra bypass detour around incident zone."""
    div = stream_engine.compute_and_activate_diversion(req.incident_id)
    return {
        "status": "success",
        "data": div
    }


@router.get("/diversion")
async def get_current_diversion():
    return {
        "status": "success",
        "data": stream_engine.active_diversion
    }


@router.get("/intersection/state")
async def get_intersection_state():
    return {
        "status": "success",
        "data": stream_engine.intersection_state,
        "signals": stream_engine.traffic_signals,
        "corridor_road_paths": stream_engine.corridor_road_paths,
    }


@router.get("/ambulances")
async def get_ambulances():
    return {
        "status": "success",
        "data": stream_engine.ambulances
    }
