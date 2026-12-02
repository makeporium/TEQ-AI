"""
Real CCTV Video Processing & Kinematic Anomaly Analyzer using YOLOv8.
Supports:
- Dynamic switching between Accident and Normal Traffic videos
- Frame-by-frame interactive debugging (play, pause, next/prev step, seek frame)
- Live confidence & IoU threshold adjustment
- Full per-object detections, pixel centroids, velocity vectors, and pairwise IoU math
- Annotated & raw JPEG buffers in memory plus /cctv_live_frame.jpg
"""

import os
import cv2
import time
import math
import random
from typing import Dict, Any, List, Optional
from ultralytics import YOLO

# Target vehicles in COCO dataset
VEHICLE_CLASSES = {2: 'car', 3: 'motorcycle', 5: 'bus', 7: 'truck'}
DEFAULT_VIDEO_DIR = "All datasets/CCTV/RoadAccidents"
NORMAL_VIDEO_DIR = "All datasets/CCTV/Normal Road"
PREVIEW_OUTPUT_PATH = "public/cctv_live_frame.jpg"

# Central Delhi CCTV Camera Grid (within cached OSMnx network bounding box)
DELHI_CAMERAS = [
    {"camera_id": "CAM-DEL-IG-01", "road": "India Gate C-Hexagon", "lat": 28.6129, "lng": 77.2295},
    {"camera_id": "CAM-DEL-CP-02", "road": "Connaught Outer Circle", "lat": 28.6315, "lng": 77.2167},
    {"camera_id": "CAM-DEL-BK-03", "road": "Barakhamba Road", "lat": 28.6295, "lng": 77.2285},
    {"camera_id": "CAM-DEL-ITO-04", "road": "ITO Junction", "lat": 28.6289, "lng": 77.2400},
    {"camera_id": "CAM-DEL-LD-05", "road": "Lodhi Road Corridor", "lat": 28.5890, "lng": 77.2210},
    {"camera_id": "CAM-DEL-CK-06", "road": "Chanakyapuri Corridor", "lat": 28.5990, "lng": 77.1950},
]


class YoloAccidentAnalyzer:
    def __init__(self, model_name: str = "yolov8n.pt"):
        print(f"[*] Initializing YOLOv8 Object Detection Model ({model_name})...")
        self.model_name = model_name
        self.model = YOLO(model_name)
        self.current_video_idx = 0
        self.current_video_name = "None"
        self.current_video_path = None
        self.current_camera = dict(DELHI_CAMERAS[0])
        self._ticks_on_clip = 0
        self.frame_stride = 12  # Advance ~0.4s per 2.5s tick during live rotation; 1 when manual stepping
        self.video_files = self._discover_videos()
        self.camera_frames: Dict[str, bytes] = {}
        self.camera_states: Dict[str, Dict[str, Any]] = {
            cam["camera_id"]: {
                **cam,
                "video_file": "Standby",
                "category": "Standby",
                "vehicles_detected": 0,
                "anomaly_score": 0.15,
                "collision_flag": False,
                "frame_num": 0,
                "last_seen": "Waiting",
                "detections": [],
                "iou_pairs": [],
                "calculation_breakdown": {},
                "active": (idx == 0),
            }
            for idx, cam in enumerate(DELHI_CAMERAS)
        }
        self.cap = None
        self.prev_centroids: List[tuple] = []
        self.playback_mode = "playing"  # "playing" | "paused"
        self.conf_threshold = 0.25
        self.iou_threshold = 0.12
        self.total_frames = 0
        self.source_fps = 30.0
        self.resolution = [640, 360]
        self._last_raw_frame = None
        self._last_frame_num = 0
        self.latest_raw_jpeg: Optional[bytes] = None
        self.latest_annotated_jpeg: Optional[bytes] = None
        self.latest_analysis: Dict[str, Any] = {
            'timestamp': time.strftime("%H:%M:%S"),
            'camera_id': self.current_camera['camera_id'],
            'road': self.current_camera['road'],
            'lat': self.current_camera['lat'],
            'lng': self.current_camera['lng'],
            'video_file': 'None',
            'category': 'Accident',
            'playback_mode': 'playing',
            'vehicles_detected': 0,
            'cars': 0,
            'trucks': 0,
            'motorcycles': 0,
            'buses': 0,
            'anomaly_score': 0.15,
            'collision_flag': False,
            'fps': 30.0,
            'source_fps': 30.0,
            'inference_ms': 0.0,
            'preprocess_ms': 0.0,
            'postprocess_ms': 0.0,
            'frame_num': 0,
            'total_frames': 0,
            'resolution': [640, 360],
            'conf_threshold': 0.25,
            'iou_threshold': 0.12,
            'detections': [],
            'iou_pairs': [],
            'calculation_breakdown': {},
            'preview_image_path': '/cctv_live_frame.jpg'
        }
        self._prewarm_cameras()
        self._open_next_video()

    def _prewarm_cameras(self) -> None:
        """Capture one real initial annotated frame for all 6 cameras so none appear blank when clicked."""
        if not self.video_files:
            return
        for idx, cam in enumerate(DELHI_CAMERAS):
            clip = self.video_files[idx % len(self.video_files)]
            cap = cv2.VideoCapture(clip)
            if not cap.isOpened():
                continue
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            pos = min(max(0, total // 3), max(0, total - 1)) if total > 10 else 0
            cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
            ret, frame = cap.read()
            cap.release()
            if not ret:
                continue
            self.current_camera = dict(cam)
            self.current_video_name = os.path.basename(clip)
            self.total_frames = total
            self._analyze_frame(frame, pos)
        self.current_camera = dict(DELHI_CAMERAS[0])

    def _discover_videos(self) -> List[str]:
        """Discovers a mixed rotation of Accident and Normal CCTV videos."""
        files = []
        if os.path.exists(DEFAULT_VIDEO_DIR):
            files.extend(
                os.path.join(DEFAULT_VIDEO_DIR, f)
                for f in sorted(os.listdir(DEFAULT_VIDEO_DIR))[:15]
                if f.endswith('.mp4')
            )
        if os.path.exists(NORMAL_VIDEO_DIR):
            files.extend(
                os.path.join(NORMAL_VIDEO_DIR, f)
                for f in sorted(os.listdir(NORMAL_VIDEO_DIR))[:12]
                if f.endswith('.mp4')
            )
        random.shuffle(files)
        return files

    def _assign_camera_for_video(self, video_name: str) -> Dict[str, Any]:
        """Deterministically or rotationally map video clip onto one of the 6 Central Delhi cameras."""
        cam = DELHI_CAMERAS[(abs(hash(video_name)) + self.current_video_idx) % len(DELHI_CAMERAS)]
        self.current_camera = dict(cam)
        return self.current_camera

    def get_camera_network(self) -> List[Dict[str, Any]]:
        """Returns latest state for all 6 monitored Central Delhi CCTV camera intersections."""
        return list(self.camera_states.values())

    def _open_video_path(self, video_path: str):
        if self.cap:
            self.cap.release()
        self.cap = cv2.VideoCapture(video_path)
        self.current_video_path = video_path
        self.current_video_name = os.path.basename(video_path)
        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        self.source_fps = round(float(self.cap.get(cv2.CAP_PROP_FPS) or 30.0), 1)
        w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 640)
        h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 360)
        self.resolution = [w, h]
        self.prev_centroids = []
        self._last_raw_frame = None
        self._last_frame_num = 0
        self._ticks_on_clip = 0
        self._assign_camera_for_video(self.current_video_name)
        print(f"[+] YOLO CCTV Engine opened {self.current_video_name} on {self.current_camera['camera_id']} ({self.total_frames} frames @ {self.source_fps} FPS)")

    def _open_next_video(self):
        """Opens next random/rotating video in mixed Accident/Normal playlist."""
        if not self.video_files:
            return
        self.current_video_idx += 1
        video_path = random.choice(self.video_files) if len(self.video_files) > 1 else self.video_files[0]
        if video_path == self.current_video_path and len(self.video_files) > 1:
            video_path = self.video_files[self.current_video_idx % len(self.video_files)]
        self._open_video_path(video_path)
        # Start near an interesting offset (~15%-40% into clip) rather than always frame 1
        if self.total_frames > 60 and self.playback_mode == "playing":
            start_pos = random.randint(min(20, self.total_frames // 5), max(25, self.total_frames // 2))
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, start_pos)

    def get_available_videos(self) -> List[Dict[str, Any]]:
        """Returns catalog of accident and normal videos for live evaluation."""
        catalog = []
        if os.path.exists(DEFAULT_VIDEO_DIR):
            for f in sorted(os.listdir(DEFAULT_VIDEO_DIR))[:15]:
                if f.endswith('.mp4'):
                    path = os.path.join(DEFAULT_VIDEO_DIR, f).replace("\\", "/")
                    catalog.append({
                        'id': f,
                        'name': f,
                        'category': 'Accident',
                        'path': path,
                        'is_active': (self.current_video_name == f)
                    })
        if os.path.exists(NORMAL_VIDEO_DIR):
            for f in sorted(os.listdir(NORMAL_VIDEO_DIR))[:12]:
                if f.endswith('.mp4'):
                    path = os.path.join(NORMAL_VIDEO_DIR, f).replace("\\", "/")
                    catalog.append({
                        'id': f,
                        'name': f,
                        'category': 'Normal Traffic',
                        'path': path,
                        'is_active': (self.current_video_name == f)
                    })
        return catalog

    def switch_video(self, video_name_or_path: str) -> Dict[str, Any]:
        """Switches active video source to test model performance."""
        target_path = None
        if os.path.exists(video_name_or_path):
            target_path = video_name_or_path
        else:
            for d in [DEFAULT_VIDEO_DIR, NORMAL_VIDEO_DIR]:
                candidate = os.path.join(d, video_name_or_path)
                if os.path.exists(candidate):
                    target_path = candidate
                    break

        if not target_path:
            return {'status': 'error', 'message': f'Video file not found: {video_name_or_path}'}

        self._open_video_path(target_path)
        res = self.process_next_frame(force_read=True)
        return {
            'status': 'success',
            'video_name': self.current_video_name,
            'category': 'Normal Traffic' if 'Normal' in self.current_video_name else 'Accident',
            'analysis': res
        }

    def control_playback(
        self,
        action: str,
        frame_num: Optional[int] = None,
        conf_threshold: Optional[float] = None,
        iou_threshold: Optional[float] = None
    ) -> Dict[str, Any]:
        """Controls video frame inspection: play, pause, step, prev, seek, reset, thresholds."""
        if conf_threshold is not None:
            self.conf_threshold = float(max(0.05, min(0.95, conf_threshold)))
        if iou_threshold is not None:
            self.iou_threshold = float(max(0.01, min(0.75, iou_threshold)))

        action = (action or "").lower()
        if action == "play":
            self.playback_mode = "playing"
            analysis = self.process_next_frame(force_read=True)
        elif action == "pause":
            self.playback_mode = "paused"
            if self._last_raw_frame is not None:
                analysis = self._analyze_frame(self._last_raw_frame.copy(), self._last_frame_num)
            else:
                analysis = self.process_next_frame(force_read=True)
        elif action == "step":
            self.playback_mode = "paused"
            analysis = self.process_next_frame(force_read=True)
        elif action == "prev":
            self.playback_mode = "paused"
            target_frame = max(0, self._last_frame_num - 2)
            if self.cap and self.cap.isOpened():
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
            analysis = self.process_next_frame(force_read=True)
        elif action == "seek" and frame_num is not None:
            self.playback_mode = "paused"
            bounded = max(0, min(max(0, self.total_frames - 1), int(frame_num)))
            if self.cap and self.cap.isOpened():
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, bounded)
            analysis = self.process_next_frame(force_read=True)
        elif action == "reset":
            if self.cap and self.cap.isOpened():
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            self.prev_centroids = []
            analysis = self.process_next_frame(force_read=True)
        elif action == "thresholds":
            if self._last_raw_frame is not None:
                analysis = self._analyze_frame(self._last_raw_frame.copy(), self._last_frame_num)
            else:
                analysis = self.process_next_frame(force_read=True)
        else:
            analysis = self.latest_analysis

        return {'status': 'success', 'action': action, 'analysis': analysis}

    def jump_to_crash_demo(self) -> Dict[str, Any]:
        """Demo helper: switches to a busy Accident clip frame with genuine vehicle overlap on a Delhi camera."""
        acc_files = [p for p in self.video_files if "RoadAccidents" in p]
        if not acc_files:
            return self.process_next_frame(force_read=True)
        random.shuffle(acc_files)
        best_res = None
        best_frame = None
        best_clip = acc_files[0]
        for clip in acc_files[:3]:
            self._open_video_path(clip)
            probes = [15, 45, 90, 140, 210, 290]
            for pos in probes:
                if pos >= max(1, self.total_frames):
                    continue
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
                ret, frame = self.cap.read()
                if not ret:
                    continue
                res = self._analyze_frame(frame.copy(), int(self.cap.get(cv2.CAP_PROP_POS_FRAMES)))
                if best_res is None or res.get("anomaly_score", 0) > best_res.get("anomaly_score", 0):
                    best_res = res
                    best_frame = frame.copy()
                    best_clip = clip
                if res.get("collision_flag"):
                    self._last_raw_frame = frame.copy()
                    self._last_frame_num = res["frame_num"]
                    return res
        if best_res and best_frame is not None:
            self._open_video_path(best_clip)
            self._last_raw_frame = best_frame.copy()
            self._last_frame_num = best_res["frame_num"]
            return self._analyze_frame(best_frame, best_res["frame_num"])
        return self.process_next_frame(force_read=True)

    def process_next_frame(self, force_read: bool = False) -> Dict[str, Any]:
        """
        Reads next frame (unless paused and not forced), runs YOLOv8 + full math,
        and returns structured detection/IoU metrics across rotating Delhi cameras.
        """
        if self.playback_mode == "paused" and not force_read and self._last_raw_frame is not None:
            return self.latest_analysis

        if not self.cap or not self.cap.isOpened():
            self._open_next_video()
            if not self.cap or not self.cap.isOpened():
                return self.latest_analysis

        # During live continuous play, rotate clips every 10 ticks and stride frames so multiple clips & cameras play
        if self.playback_mode == "playing" and not force_read:
            self._ticks_on_clip += 1
            if self._ticks_on_clip > 10:
                self._open_next_video()
            elif self.total_frames > 0:
                next_pos = min(max(0, self.total_frames - 1), self._last_frame_num + self.frame_stride)
                if next_pos >= self.total_frames - 2:
                    self._open_next_video()
                else:
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, next_pos)

        ret, frame = self.cap.read()
        if not ret:
            if self.current_video_path and self.playback_mode == "paused":
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            else:
                self._open_next_video()
            ret, frame = self.cap.read()
            if not ret:
                return self.latest_analysis

        frame_num = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES))
        self._last_raw_frame = frame.copy()
        self._last_frame_num = frame_num
        return self._analyze_frame(frame, frame_num)

    def _nearest_prev_displacement(self, cx: int, cy: int) -> float:
        if not self.prev_centroids:
            return 0.0
        best = min(
            math.hypot(cx - px, cy - py)
            for (px, py) in self.prev_centroids
        )
        return round(best, 1) if best < 85.0 else 0.0

    def _analyze_frame(self, frame, frame_num: int) -> Dict[str, Any]:
        h, w = frame.shape[:2]
        self.resolution = [w, h]

        # Encode raw frame before drawing annotations
        ok_raw, buf_raw = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
        if ok_raw:
            self.latest_raw_jpeg = buf_raw.tobytes()

        t_start = time.perf_counter()
        # Class-agnostic NMS prevents single-vehicle dual labels (e.g. car + bus at IoU=1.0)
        results = self.model(
            frame, conf=self.conf_threshold, iou=0.55, agnostic_nms=True, verbose=False
        )[0]
        total_ms = (time.perf_counter() - t_start) * 1000
        speed_dict = getattr(results, 'speed', {}) or {}
        preprocess_ms = round(float(speed_dict.get('preprocess', 0.0)), 2)
        inference_ms = round(float(speed_dict.get('inference', total_ms)), 2)
        postprocess_ms = round(float(speed_dict.get('postprocess', 0.0)), 2)

        detected_vehicles = []
        car_count = truck_count = motorcycle_count = bus_count = 0
        current_centroids = []

        for box in results.boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            if conf < self.conf_threshold or cls_id not in VEHICLE_CLASSES:
                continue

            xyxy = box.xyxy[0].cpu().numpy()
            x1, y1, x2, y2 = [int(v) for v in xyxy]
            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
            bw, bh = max(1, x2 - x1), max(1, y2 - y1)
            area_px = bw * bh
            label = VEHICLE_CLASSES[cls_id]
            if label == 'car':
                car_count += 1
            elif label == 'truck':
                truck_count += 1
            elif label == 'motorcycle':
                motorcycle_count += 1
            elif label == 'bus':
                bus_count += 1

            disp_px = self._nearest_prev_displacement(cx, cy)
            idx_num = len(detected_vehicles) + 1
            detected_vehicles.append({
                'id': idx_num,
                'label': label,
                'coco_class_id': cls_id,
                'conf': round(conf, 4),
                'conf_pct': round(conf * 100, 1),
                'bbox': [x1, y1, x2, y2],
                'width_px': bw,
                'height_px': bh,
                'area_px': area_px,
                'centroid': [cx, cy],
                'displacement_px': disp_px
            })
            current_centroids.append((cx, cy))

            color = (0, 220, 255) if label == 'car' else ((255, 165, 0) if label == 'truck' else (200, 120, 255))
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.circle(frame, (cx, cy), 3, (0, 255, 255), -1)
            cv2.putText(
                frame,
                f"#{idx_num} {label} {conf*100:.0f}%",
                (x1, max(y1 - 6, 14)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                color,
                1
            )

        self.prev_centroids = current_centroids

        # Pairwise Intersection-over-Union (IoU) & Proximity Analysis
        anomaly_score = 0.15
        collision_detected = False
        max_iou = 0.0
        iou_pairs = []

        n_veh = len(detected_vehicles)
        for i in range(n_veh):
            for j in range(i + 1, n_veh):
                v1 = detected_vehicles[i]
                v2 = detected_vehicles[j]
                b1 = v1['bbox']
                b2 = v2['bbox']
                ix1 = max(b1[0], b2[0])
                iy1 = max(b1[1], b2[1])
                ix2 = min(b1[2], b2[2])
                iy2 = min(b1[3], b2[3])
                iw = max(0, ix2 - ix1)
                ih = max(0, iy2 - iy1)
                inter_area = iw * ih
                a1 = v1['area_px']
                a2 = v2['area_px']
                union_area = max(1, a1 + a2 - inter_area)
                iou = inter_area / float(union_area)
                c_dist = math.hypot(v1['centroid'][0] - v2['centroid'][0], v1['centroid'][1] - v2['centroid'][1])
                triggered = bool(iou > self.iou_threshold)

                iou_pairs.append({
                    'pair': f"#{v1['id']} {v1['label']} vs #{v2['id']} {v2['label']}",
                    'intersection_px': int(inter_area),
                    'union_px': int(union_area),
                    'area_a': int(a1),
                    'area_b': int(a2),
                    'iou': round(iou, 4),
                    'centroid_distance_px': round(c_dist, 1),
                    'triggered': triggered,
                    'inter_box': [ix1, iy1, ix2, iy2] if inter_area > 0 else None
                })

                if iou > max_iou:
                    max_iou = iou
                if triggered:
                    anomaly_score = max(anomaly_score, 0.88 + min(0.11, iou * 0.1))
                    collision_detected = True
                    # Shade overlapping impact zone on annotated frame
                    overlay = frame.copy()
                    cv2.rectangle(overlay, (ix1, iy1), (ix2, iy2), (0, 0, 255), -1)
                    cv2.addWeighted(overlay, 0.35, frame, 0.65, 0, frame)
                    cv2.rectangle(frame, (ix1, iy1), (ix2, iy2), (0, 255, 255), 2)
                    cx_mid = (ix1 + ix2) // 2
                    cy_mid = (iy1 + iy2) // 2
                    cv2.circle(frame, (cx_mid, cy_mid), 16, (0, 0, 255), 2)
                    cv2.putText(
                        frame,
                        f"OVERLAP IoU={iou:.2f}",
                        (max(6, cx_mid - 50), max(22, cy_mid - 20)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
                        (0, 0, 255),
                        2
                    )

        iou_pairs.sort(key=lambda item: (-item['iou'], item['centroid_distance_px']))

        density_boost = n_veh > 4
        if density_boost:
            anomaly_score = max(anomaly_score, 0.65)

        # HUD banner on annotated image
        cv2.putText(
            frame,
            f"CAM: {self.current_video_name} | FRAME: {frame_num}/{self.total_frames} | VEH: {n_veh}",
            (8, 16),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (0, 255, 0),
            1
        )
        status_text = "OVERLAP HEURISTIC FLAGGED" if collision_detected else "NORMAL FLOW"
        status_color = (0, 0, 255) if collision_detected else (0, 255, 0)
        cv2.putText(
            frame,
            f"YOLO({self.model_name}): {status_text} | Score={anomaly_score:.2f} | MaxIoU={max_iou:.3f}",
            (8, 34),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            status_color,
            1
        )

        # Encode annotated JPEG in memory and save per-camera snapshot
        ok_ann, buf_ann = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        if ok_ann:
            jpg_bytes = buf_ann.tobytes()
            self.latest_annotated_jpeg = jpg_bytes
            self.camera_frames[self.current_camera['camera_id']] = jpg_bytes
        try:
            os.makedirs("public", exist_ok=True)
            cv2.imwrite(PREVIEW_OUTPUT_PATH, frame)
        except Exception:
            pass

        category = 'Normal Traffic' if 'Normal' in self.current_video_name else 'Accident'
        now_ts = time.strftime("%H:%M:%S")
        cam_id = self.current_camera['camera_id']
        breakdown = {
            'model_name': self.model_name,
            'classes_monitored': VEHICLE_CLASSES,
            'base_score': 0.15,
            'vehicle_count': n_veh,
            'density_boost_applied': density_boost,
            'max_iou_observed': round(max_iou, 4),
            'iou_threshold': self.iou_threshold,
            'conf_threshold': self.conf_threshold,
            'collision_rule_triggered': collision_detected,
            'final_anomaly_score': round(anomaly_score, 3),
            'preprocess_ms': preprocess_ms,
            'inference_ms': inference_ms,
            'postprocess_ms': postprocess_ms,
            'total_pipeline_ms': round(total_ms, 2),
            'downstream_flow': (
                'YOLO frame analysis -> Kafka topic cctv-events -> PySpark spatial-temporal join '
                '-> Kafka fused-events -> RF/XGBoost severity -> SQLite & Dashboard'
            )
        }
        for cid, st in self.camera_states.items():
            st['active'] = (cid == cam_id)
        self.camera_states[cam_id] = {
            **self.current_camera,
            'video_file': self.current_video_name,
            'category': category,
            'vehicles_detected': n_veh,
            'anomaly_score': round(anomaly_score, 3),
            'collision_flag': collision_detected,
            'max_iou': round(max_iou, 4),
            'frame_num': frame_num,
            'total_frames': self.total_frames,
            'last_seen': now_ts,
            'detections': detected_vehicles,
            'iou_pairs': iou_pairs[:12],
            'calculation_breakdown': breakdown,
            'active': True,
        }

        self.latest_analysis = {
            'timestamp': now_ts,
            'camera_id': cam_id,
            'road': self.current_camera['road'],
            'lat': self.current_camera['lat'],
            'lng': self.current_camera['lng'],
            'video_file': self.current_video_name,
            'category': category,
            'playback_mode': self.playback_mode,
            'vehicles_detected': n_veh,
            'cars': car_count,
            'trucks': truck_count,
            'motorcycles': motorcycle_count,
            'buses': bus_count,
            'anomaly_score': round(anomaly_score, 3),
            'collision_flag': collision_detected,
            'fps': round(1000 / total_ms, 2) if total_ms > 0 else 0.0,
            'source_fps': self.source_fps,
            'inference_ms': inference_ms,
            'preprocess_ms': preprocess_ms,
            'postprocess_ms': postprocess_ms,
            'frame_num': frame_num,
            'total_frames': self.total_frames,
            'resolution': self.resolution,
            'conf_threshold': self.conf_threshold,
            'iou_threshold': self.iou_threshold,
            'detections': detected_vehicles,
            'iou_pairs': iou_pairs[:12],
            'calculation_breakdown': breakdown,
            'preview_image_path': '/api/cctv/frame'
        }
        return self.latest_analysis


# Global analyzer instance
yolo_cctv_analyzer = YoloAccidentAnalyzer()
