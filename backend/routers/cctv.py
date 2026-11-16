"""
CCTV Video Switcher & Visual Telemetry Router
Allows dynamic switching between Accident videos and Normal Traffic videos
to demonstrate YOLOv8 model kinematics & anomaly detection in real time.
"""

from fastapi import APIRouter
from pydantic import BaseModel, Field
from cctv.yolo_accident_analyzer import yolo_cctv_analyzer

router = APIRouter(prefix="/api/cctv", tags=["cctv"])

class SwitchVideoRequest(BaseModel):
    video_name: str = Field(..., description="Filename or path of CCTV video to analyze")

@router.get("/videos")
async def list_cctv_videos():
    """Returns available CCTV videos categorized by Accident vs Normal Traffic."""
    catalog = yolo_cctv_analyzer.get_available_videos()
    return {
        "status": "success",
        "current_video": getattr(yolo_cctv_analyzer, 'current_video_name', 'Unknown'),
        "count": len(catalog),
        "data": catalog
    }

@router.post("/switch")
async def switch_cctv_video(req: SwitchVideoRequest):
    """Dynamically switches active CCTV video for live YOLO processing."""
    res = yolo_cctv_analyzer.switch_video(req.video_name)
    return res

@router.get("/current")
async def get_current_cctv_analysis():
    """Returns latest YOLOv8 detection analysis and preview image path."""
    return {
        "status": "success",
        "current_video": getattr(yolo_cctv_analyzer, 'current_video_name', 'Unknown'),
        "data": yolo_cctv_analyzer.latest_analysis
    }
