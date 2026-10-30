"""
Dispatch & Decision Engine Router
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional
from backend.kafka_consumer import stream_engine

router = APIRouter(prefix="/api", tags=["dispatch"])

class DispatchRequest(BaseModel):
    ambulance_id: str = "AMB-03"
    incident_id: str = "INC-0101"
    dest_lat: float = 28.5720
    dest_lng: float = 77.2120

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

@router.get("/ambulances")
async def get_ambulances():
    return {
        "status": "success",
        "data": stream_engine.ambulances
    }
