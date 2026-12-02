"""
CCTV Video Switcher, Playback Controller & Frame Calculation Router
Allows dynamic switching between Accident and Normal Traffic videos,
frame-by-frame stepping, threshold tuning, and streaming raw/annotated frames.
"""

from typing import Optional
from fastapi import APIRouter, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from cctv.yolo_accident_analyzer import yolo_cctv_analyzer

router = APIRouter(prefix="/api/cctv", tags=["cctv"])


class SwitchVideoRequest(BaseModel):
    video_name: str = Field(..., description="Filename or path of CCTV video to analyze")


class PlaybackControlRequest(BaseModel):
    action: str = Field(..., description="play | pause | step | prev | seek | reset | thresholds")
    frame_num: Optional[int] = Field(None, description="Target 0-based frame index for seek")
    conf_threshold: Optional[float] = Field(None, description="YOLO confidence threshold (0.05-0.95)")
    iou_threshold: Optional[float] = Field(None, description="Pairwise overlap IoU threshold (0.01-0.75)")


@router.get("/videos")
async def list_cctv_videos():
    """Returns available CCTV videos categorized by Accident vs Normal Traffic."""
    catalog = yolo_cctv_analyzer.get_available_videos()
    return {
        "status": "success",
        "current_video": yolo_cctv_analyzer.current_video_name,
        "count": len(catalog),
        "data": catalog
    }


@router.post("/switch")
async def switch_cctv_video(req: SwitchVideoRequest):
    """Dynamically switches active CCTV video for live YOLO processing."""
    return yolo_cctv_analyzer.switch_video(req.video_name)


@router.post("/control")
async def control_cctv_playback(req: PlaybackControlRequest):
    """Play, pause, step frame-by-frame, seek, reset, or adjust YOLO/IoU thresholds."""
    return yolo_cctv_analyzer.control_playback(
        action=req.action,
        frame_num=req.frame_num,
        conf_threshold=req.conf_threshold,
        iou_threshold=req.iou_threshold,
    )


@router.get("/current")
async def get_current_cctv_analysis():
    """Returns latest YOLOv8 detection analysis, bounding boxes, and pairwise IoU math."""
    return {
        "status": "success",
        "current_video": yolo_cctv_analyzer.current_video_name,
        "data": yolo_cctv_analyzer.latest_analysis
    }


@router.get("/frame")
async def get_cctv_frame(raw: bool = Query(False), camera_id: Optional[str] = Query(None)):
    """Returns the latest annotated or raw frame JPEG directly from RAM (supports per-camera snapshots)."""
    if camera_id and not raw and camera_id in yolo_cctv_analyzer.camera_frames:
        return Response(
            content=yolo_cctv_analyzer.camera_frames[camera_id],
            media_type="image/jpeg",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"}
        )
    if yolo_cctv_analyzer.latest_annotated_jpeg is None:
        yolo_cctv_analyzer.process_next_frame(force_read=True)
    img_bytes = yolo_cctv_analyzer.latest_raw_jpeg if raw else yolo_cctv_analyzer.latest_annotated_jpeg
    if not img_bytes:
        return Response(status_code=404)
    return Response(
        content=img_bytes,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"}
    )
