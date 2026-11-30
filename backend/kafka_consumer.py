"""
Real-Time Stream Engine & State Store
Publishes & consumes multi-modal telemetry across Apache Kafka + Spark Structured Streaming,
runs live inference via 4 trained ML models, updates ambulance kinematics along
OpenStreetMap Dijkstra routes, computes live civilian diversion corridors & intersection
preemption state, and broadcasts live state via WebSockets.
"""

import asyncio
import os
import time
import math
import random
from datetime import datetime
from backend.ml_inference import ml_engine
from backend.websocket_manager import ws_manager
from backend.graph_router import delhi_router
from backend.database import save_incident, save_dispatch
from backend.weather_service import weather_service
from backend.kafka_bridge import kafka_bridge
from cctv.yolo_accident_analyzer import yolo_cctv_analyzer

# Initial ambulance fleet deployed within the Central Delhi OSM graph bounding box
DEFAULT_AMBULANCES = [
    {'id': 'AMB-01', 'lat': 28.6250, 'lng': 77.2050, 'currentRoad': 'Connaught Outer Circle', 'status': 'Patrolling', 'targetIncident': None, 'eta': '5.0 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-02', 'lat': 28.5890, 'lng': 77.2210, 'currentRoad': 'Lodhi Road', 'status': 'Patrolling', 'targetIncident': None, 'eta': '4.2 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-03', 'lat': 28.6380, 'lng': 77.2280, 'currentRoad': 'Barakhamba Road', 'status': 'Patrolling', 'targetIncident': None, 'eta': '3.8 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-04', 'lat': 28.5990, 'lng': 77.1950, 'currentRoad': 'Chanakyapuri Corridor', 'status': 'Patrolling', 'targetIncident': None, 'eta': '6.1 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-05', 'lat': 28.6450, 'lng': 77.1850, 'currentRoad': 'Pusa Road', 'status': 'Patrolling', 'targetIncident': None, 'eta': '5.5 mins', 'route_coords': [], 'route_idx': 0}
]

MONITORED_CORRIDORS = [
    {'name': 'India Gate C-Hexagon', 'lat': 28.6129, 'lng': 77.2295, 'free_flow_kmh': 48.0, 'axis': 'NS'},
    {'name': 'ITO Junction', 'lat': 28.6289, 'lng': 77.2400, 'free_flow_kmh': 45.0, 'axis': 'EW'},
    {'name': 'Connaught Outer Circle', 'lat': 28.6315, 'lng': 77.2167, 'free_flow_kmh': 40.0, 'axis': 'EW'},
    {'name': 'Barakhamba Road', 'lat': 28.6295, 'lng': 77.2285, 'free_flow_kmh': 46.0, 'axis': 'EW'},
    {'name': 'Lodhi Road Corridor', 'lat': 28.5890, 'lng': 77.2210, 'free_flow_kmh': 50.0, 'axis': 'NS'},
]


class CityPulseStreamEngine:
    def __init__(self):
        self.ambulances = [dict(a) for a in DEFAULT_AMBULANCES]
        self.incidents = []
        self.events_log = []
        self.corridor_histories = {
            c['name']: [c['free_flow_kmh'] - i * 1.2 for i in range(5)]
            for c in MONITORED_CORRIDORS
        }
        self.corridor_delays = []
        self.prediction_curve = []
        self.active_diversion = None
        self.diversion_enabled = False
        self.hospital_allocations = {}
        self.intersection_state = {
            'corridor_name': 'India Gate C-Hexagon Junction',
            'ns_light': 'GREEN',
            'ew_light': 'RED',
            'densities': {'North': 2, 'South': 1, 'East': 3, 'West': 2},
            'preemption_active': False,
            'preemption_unit': None,
            'reason': 'Synchronized adaptive phase using corridor speed & YOLO vehicle count',
            'phase_countdown_s': 15,
            'updated_at': datetime.now().strftime("%H:%M:%S"),
        }
        self.stream_metrics = {
            'cctv_fps': 0.0,
            'ambulances_active': 5,
            'weather_temp_c': None,
            'events_processed': 0,
            'ml_latency_ms': 0.0,
            'active_incidents': 0,
            'stream_mode': 'apache_kafka_spark' if kafka_bridge.enabled else 'local_recorded_video_replay',
            'kafka_enabled': kafka_bridge.enabled,
            'kafka_connected': False,
            'kafka_published': 0,
            'kafka_consumed': 0,
            'spark_enabled': os.getenv("SPARK_ENABLED", "false").lower() == "true",
            'spark_connected': False,
            'spark_fused_count': 0,
            'last_event_source': None,
        }
        self.latest_kafka_payloads = {}
        self._broker_metadata = {}
        self.is_running = False
        self._last_camera_incident_at = 0.0
        self._next_video_incident_id = 102
        self._refresh_corridor_forecasts()

    def _refresh_corridor_forecasts(self):
        """Compute rolling LSTM 15-min forecasts and derived travel delays across all 5 Delhi corridors."""
        delays = []
        target_speed = 35.0
        for c in MONITORED_CORRIDORS:
            hist = self.corridor_histories[c['name']]
            base = c['free_flow_kmh']
            # Slow corridor speeds dynamically if an active/candidate incident sits within 700m
            near_penalty = 0.0
            for inc in self.incidents:
                d_km = math.hypot((c['lat'] - inc['lat']) * 111.0, (c['lng'] - inc['lng']) * 97.0)
                if d_km < 0.7:
                    near_penalty = max(near_penalty, (1.0 - d_km / 0.7) * (0.45 + 0.1 * inc.get('severity', 2)))
            cur_speed = max(9.0, round(base * (1.0 - near_penalty) + random.uniform(-1.5, 1.5), 1))
            hist.append(cur_speed)
            if len(hist) > 5:
                del hist[0]
            lstm_15m = ml_engine.forecast_speed(hist)
            delay_min = max(0, round((3.0 / max(lstm_15m, 8.0) - 3.0 / base) * 60.0))
            delays.append({
                'corridor': c['name'],
                'lat': c['lat'],
                'lng': c['lng'],
                'current_kmh': cur_speed,
                'lstm_15m_kmh': lstm_15m,
                'delay_minutes': delay_min,
                'axis': c['axis'],
                'severity': 'high' if delay_min >= 8 else ('medium' if delay_min >= 3 else 'low'),
            })
            if c['name'] == 'India Gate C-Hexagon':
                target_speed = lstm_15m

        self.corridor_delays = sorted(delays, key=lambda item: -item['delay_minutes'])
        avg_now = sum(d['current_kmh'] for d in delays) / max(1, len(delays))
        avg_15m = sum(d['lstm_15m_kmh'] for d in delays) / max(1, len(delays))
        congestion_base = max(10, min(95, round(100 - (avg_now / 48.0) * 75)))
        congestion_peak = max(congestion_base + 5, min(98, round(100 - (avg_15m / 48.0) * 80) + len(self.incidents) * 6))
        with_diversion = max(15, round(congestion_peak * (0.62 if self.diversion_enabled else 0.72)))
        self.prediction_curve = [
            {'label': 'Now', 'baseline': congestion_base, 'no_diversion': congestion_base, 'with_diversion': congestion_base},
            {'label': '10m', 'baseline': congestion_base, 'no_diversion': min(98, congestion_base + 12), 'with_diversion': max(15, congestion_base - 4)},
            {'label': '20m', 'baseline': congestion_base, 'no_diversion': congestion_peak, 'with_diversion': round((congestion_base + with_diversion) * 0.5)},
            {'label': '30m', 'baseline': congestion_base, 'no_diversion': min(98, congestion_peak + 4), 'with_diversion': with_diversion},
            {'label': '40m', 'baseline': congestion_base, 'no_diversion': max(20, congestion_peak - 5), 'with_diversion': max(15, with_diversion - 8)},
            {'label': '50m', 'baseline': congestion_base, 'no_diversion': max(20, congestion_peak - 12), 'with_diversion': max(15, with_diversion - 12)},
            {'label': '60m', 'baseline': congestion_base, 'no_diversion': max(20, congestion_peak - 18), 'with_diversion': max(15, with_diversion - 16)},
        ]
        self._update_intersection_state(target_speed)
        return target_speed

    def _update_intersection_state(self, lstm_speed_kmh: float):
        """Updates intersection traffic signal controller from real CCTV count, corridor speed, and ambulance dispatch."""
        active_dispatch = next((a for a in self.ambulances if a['status'] == 'Dispatched'), None)
        yolo_veh = int(yolo_cctv_analyzer.latest_analysis.get('vehicles_detected', 2))

        ns_delay = max((d['delay_minutes'] for d in self.corridor_delays if d['axis'] == 'NS'), default=0)
        ew_delay = max((d['delay_minutes'] for d in self.corridor_delays if d['axis'] == 'EW'), default=0)
        ns_q = min(12, max(1, yolo_veh + ns_delay // 2))
        ew_q = min(12, max(1, round(3 + ew_delay / 2)))

        if active_dispatch:
            # Preempt signals toward corridor of approaching emergency vehicle
            ns_priority = abs(active_dispatch['lat'] - 28.6129) >= abs(active_dispatch['lng'] - 77.2295)
            ns_light = 'GREEN' if ns_priority else 'RED'
            ew_light = 'RED' if ns_priority else 'GREEN'
            preempt = True
            unit_id = active_dispatch['id']
            reason = f"GREEN WAVE PREEMPTION for {unit_id} (ETA {active_dispatch['eta']})"
        else:
            preempt = False
            unit_id = None
            if ns_q >= ew_q:
                ns_light, ew_light = 'GREEN', 'RED'
                reason = f"Adaptive Priority -> N/S Corridor (Queue {ns_q} veh, LSTM {lstm_speed_kmh} km/h)"
            else:
                ns_light, ew_light = 'RED', 'GREEN'
                reason = f"Adaptive Priority -> E/W Corridor (Queue {ew_q} veh, LSTM {lstm_speed_kmh} km/h)"

        self.intersection_state = {
            'corridor_name': 'India Gate C-Hexagon / AIIMS Corridor',
            'ns_light': ns_light,
            'ew_light': ew_light,
            'densities': {
                'North': max(1, ns_q // 2 + (ns_q % 2)),
                'South': max(1, ns_q // 2),
                'East': max(1, ew_q // 2 + (ew_q % 2)),
                'West': max(1, ew_q // 2),
            },
            'preemption_active': preempt,
            'preemption_unit': unit_id,
            'reason': reason,
            'lstm_corridor_speed_kmh': lstm_speed_kmh,
            'yolo_vehicles_observed': yolo_veh,
            'diversion_active': self.diversion_enabled,
            'updated_at': datetime.now().strftime("%H:%M:%S"),
        }

    def compute_and_activate_diversion(self, incident_id: str | None = None) -> dict:
        """Computes a genuine OSM Dijkstra civilian bypass route avoiding the target incident zone."""
        inc = next((i for i in self.incidents if i['id'] == incident_id), None) or (self.incidents[0] if self.incidents else None)
        lat = inc['lat'] if inc else 28.6129
        lng = inc['lng'] if inc else 77.2295
        pred_speed = float((inc or {}).get('ml_metadata', {}).get('predicted_speed_15m', 22.0))
        div = delhi_router.compute_diversion_corridor(lat, lng, predicted_speed_kmh=pred_speed)
        div['incident_id'] = inc['id'] if inc else 'DEFAULT-ZONE'
        div['road'] = inc['road'] if inc else 'India Gate C-Hexagon'
        self.active_diversion = div
        self.diversion_enabled = True
        self._refresh_corridor_forecasts()

        self.events_log.insert(0, {
            'id': f"EVT-{len(self.events_log)+1:03d}",
            'time': datetime.now().strftime("%H:%M:%S"),
            'type': 'TRAFFIC',
            'title': f"Computed OSM Diversion Bypass Around {div['road']}",
            'desc': f"{div['nodes_traversed']} nodes · {div['distance_meters']}m ({div['eta_minutes']} min detour, {div['penalized_edges']} blocked edges avoided)",
            'highlight': True,
        })
        self.events_log = self.events_log[:50]
        return div

    def _create_video_candidate(self, cctv_data: dict, live_w: dict, source: str, spark_meta: dict | None = None) -> bool:
        """Turn a camera heuristic into an explicitly review-required candidate."""
        if not cctv_data.get('collision_flag'):
            return False
        if time.monotonic() - self._last_camera_incident_at < 20:
            return False

        features = {
            'Temperature(F)': live_w['temperature_f'],
            'Humidity(%)': live_w['humidity_pct'],
            'Visibility(mi)': live_w['visibility_miles'],
            'Wind_Speed(mph)': live_w['wind_speed_mph'],
            'Precipitation(in)': live_w['precipitation_in'],
            'Traffic_Signal': 0, 'Junction': 0, 'Crossing': 0,
            'Is_Day': 1 if 6 <= datetime.now().hour <= 18 else 0,
            'Hour': datetime.now().hour,
            'DayOfWeek': datetime.now().weekday(), 'Month': datetime.now().month,
        }
        rf_result = ml_engine.predict_incident(features)
        xgb_result = ml_engine.predict_severity(features)
        pred_speed = self._refresh_corridor_forecasts()
        now_str = datetime.now().strftime("%H:%M:%S")

        ml_meta = {
            'rf_confidence': round(rf_result['incident_probability'] * 100, 1),
            'xgb_severity': xgb_result['severity_label'],
            'predicted_speed_15m': pred_speed,
            'forecast_data_source': 'rolling_corridor_telemetry_plus_synthetic_lstm',
            'camera_anomaly_score': cctv_data['anomaly_score'],
            'camera_video_file': cctv_data.get('video_file', yolo_cctv_analyzer.current_video_name),
            'camera_frame_num': cctv_data.get('frame_num'),
            'manual_review_required': True,
        }
        if spark_meta:
            ml_meta.update(spark_meta)

        incident = {
            'id': f"INC-CCTV-{self._next_video_incident_id:04d}",
            'type': 'Possible Road Incident',
            'severity': xgb_result['severity_level'],
            'severity_label': xgb_result['severity_label'],
            'lat': float(cctv_data.get('lat', 28.6129)),
            'lng': float(cctv_data.get('lng', 77.2295)),
            'road': cctv_data.get('road', 'India Gate C-Hexagon (Recorded CCTV Replay)'),
            'description': (
                f"{source}: YOLOv8 overlap heuristic flagged frame "
                f"{cctv_data.get('frame_num', 'unknown')} in {cctv_data.get('video_file', 'camera stream')}. "
                "Manual review required."
            ),
            'timestamp': now_str,
            'status': 'Candidate',
            'source': source,
            'ml_metadata': ml_meta,
        }
        self._next_video_incident_id += 1
        self._last_camera_incident_at = time.monotonic()
        self.incidents.insert(0, incident)
        self.incidents = self.incidents[:15]
        save_incident(incident)

        self.active_diversion = delhi_router.compute_diversion_corridor(
            incident['lat'], incident['lng'], predicted_speed_kmh=pred_speed
        )
        self.events_log.insert(0, {
            'id': f"EVT-{len(self.events_log)+1:03d}",
            'time': now_str,
            'type': 'CCTV_REPLAY' if 'spark' not in source else 'INCIDENTS',
            'title': f"Video Candidate ({xgb_result['severity_label']}) via {source}",
            'desc': f"{cctv_data.get('video_file', 'camera')} frame {cctv_data.get('frame_num', '?')} | IoU Anomaly {cctv_data['anomaly_score']}",
            'highlight': True,
            'source': source,
        })
        self.events_log = self.events_log[:50]
        self.stream_metrics['last_event_source'] = source
        return True

    async def ingest_kafka_event(self, topic: str, payload: dict, metadata: dict) -> None:
        """Receive real Apache Kafka consumer records with broker partition/offset metadata."""
        self.stream_metrics['kafka_connected'] = True
        self.stream_metrics['kafka_consumed'] = kafka_bridge.messages_consumed
        self.stream_metrics['stream_mode'] = 'apache_kafka_spark'
        self._broker_metadata[topic] = metadata
        self.latest_kafka_payloads[topic] = {"topic": topic, **metadata, **payload}

        if topic == 'cctv-events' and not self.stream_metrics['spark_enabled']:
            live_w = weather_service.get_current_weather()
            self._create_video_candidate(payload, live_w, 'apache_kafka_recorded_video_replay')
        elif topic == 'fused-events':
            self.stream_metrics['spark_connected'] = True
            self.stream_metrics['spark_fused_count'] += 1
            self.stream_metrics['last_event_source'] = 'apache_spark_fused_event'
            fused_camera = {
                'collision_flag': payload.get('cctv_collision', False),
                'anomaly_score': payload.get('cctv_anomaly', 0.0),
                'camera_id': payload.get('camera_id'),
                'video_file': payload.get('video_file', 'Kafka/Spark fused stream'),
                'frame_num': payload.get('frame_num', payload.get('event_time')),
                'lat': payload.get('lat', 28.6129),
                'lng': payload.get('lng', 77.2295),
                'road': payload.get('road', 'India Gate C-Hexagon (Spark Fused)'),
            }
            weather = {
                'temperature_f': payload.get('temperature_f', 75.0),
                'humidity_pct': payload.get('humidity_pct', 70.0),
                'visibility_miles': payload.get('visibility_mi', 3.0),
                'wind_speed_mph': payload.get('wind_speed_mph', 5.0),
                'precipitation_in': payload.get('precipitation_in', 0.0),
            }
            spark_meta = {
                'spark_joined': True,
                'spark_vector_size': payload.get('vector_size', 8),
                'acoustic_peak_db': payload.get('acoustic_peak_db'),
                'observed_speed_kmh': payload.get('observed_speed_kmh'),
                'kafka_partition': metadata.get('partition'),
                'kafka_offset': metadata.get('offset'),
            }
            self._create_video_candidate(fused_camera, weather, 'apache_spark_fused_event', spark_meta=spark_meta)

    def dispatch_ambulance(self, ambulance_id: str, incident_id: str, dest_lat: float, dest_lng: float) -> dict:
        """Dispatches specified ambulance along a real localized-penalty Dijkstra path."""
        amb = next((a for a in self.ambulances if a['id'] == ambulance_id), None) or self.ambulances[0]
        live_w = weather_service.get_current_weather()
        rain_factor = 1.0 + (live_w.get('rain_mm', 0.0) * 0.05)
        incident = next((i for i in self.incidents if i['id'] == incident_id), None)
        predicted_speed = float((incident or {}).get('ml_metadata', {}).get('predicted_speed_15m', 35.0))

        route_data = delhi_router.compute_dijkstra_route(
            orig_lat=amb['lat'],
            orig_lng=amb['lng'],
            dest_lat=dest_lat,
            dest_lng=dest_lng,
            predicted_speed_kmh=predicted_speed,
            rain_friction_factor=rain_factor,
            incident_zones=self.incidents,
        )

        amb['status'] = 'Dispatched'
        amb['targetIncident'] = {'lat': dest_lat, 'lng': dest_lng, 'id': incident_id}
        amb['eta'] = f"{route_data['eta_minutes']} mins"
        amb['route_coords'] = route_data['polyline']
        amb['route_idx'] = 0
        amb['nodes_traversed'] = route_data['nodes_traversed']
        amb['distance_meters'] = route_data['distance_meters']
        self._refresh_corridor_forecasts()

        event = {
            'id': f"EVT-{len(self.events_log)+1:03d}",
            'time': datetime.now().strftime("%H:%M:%S"),
            'type': 'DISPATCH',
            'title': f"Ambulance {amb['id']} Dispatched via Dijkstra Route",
            'desc': f"ETA: {route_data['eta_minutes']}m | Distance: {route_data['distance_meters']}m ({route_data['nodes_traversed']} OSM nodes)",
            'highlight': True,
        }
        self.events_log.insert(0, event)
        self.events_log = self.events_log[:50]

        save_dispatch({
            'ambulance_id': amb['id'],
            'incident_id': incident_id,
            'dest_lat': dest_lat,
            'dest_lng': dest_lng,
            'eta_minutes': route_data['eta_minutes'],
            'distance_meters': route_data['distance_meters'],
            'status': 'Dispatched',
        })

        return {
            'ambulance_id': amb['id'],
            'route': route_data['polyline'],
            'eta_seconds': route_data['eta_seconds'],
            'eta_minutes': route_data['eta_minutes'],
            'distance_meters': route_data['distance_meters'],
            'nodes_traversed': route_data['nodes_traversed'],
        }

    def select_best_ambulance(self, dest_lat: float, dest_lng: float, predicted_speed_kmh: float) -> dict:
        """Choose the available ambulance with the shortest graph travel time."""
        available = [a for a in self.ambulances if a['status'] == 'Patrolling'] or self.ambulances
        live_w = weather_service.get_current_weather()
        rain_factor = 1.0 + (live_w.get('rain_mm', 0.0) * 0.05)
        options = []
        for ambulance in available:
            route = delhi_router.compute_dijkstra_route(
                ambulance['lat'], ambulance['lng'], dest_lat, dest_lng,
                predicted_speed_kmh=predicted_speed_kmh,
                rain_friction_factor=rain_factor,
                incident_zones=self.incidents,
            )
            options.append((route['eta_seconds'], ambulance, route))
        _, selected, route = min(options, key=lambda item: item[0])
        return {'ambulance': selected, 'route': route}

    def notify_hospital(self, incident_id: str, hospital_name: str = "AIIMS Trauma Centre") -> dict:
        now_str = datetime.now().strftime("%H:%M:%S")
        self.hospital_allocations[incident_id] = {
            'hospital': hospital_name,
            'bay': 'Emergency Bay 3 Reserved',
            'notified_at': now_str,
        }
        for inc in self.incidents:
            if inc['id'] == incident_id:
                inc['hospital_notified'] = True
                inc['hospital_name'] = hospital_name
        self.events_log.insert(0, {
            'id': f"EVT-{len(self.events_log)+1:03d}",
            'time': now_str,
            'type': 'SYSTEM',
            'title': f"Hospital Alert Acknowledged: {hospital_name}",
            'desc': f"Emergency Bay 3 reserved for incident {incident_id}",
            'highlight': False,
        })
        self.events_log = self.events_log[:50]
        return {'status': 'success', 'incident_id': incident_id, **self.hospital_allocations[incident_id]}

    def inject_citizen_report(self, text: str, road: str = None, lat: float = None, lng: float = None, auto_dispatch: bool = True) -> dict:
        """Processes an ad-hoc citizen emergency report using NLP Model 4 + RF/XGBoost/LSTM + Dijkstra."""
        now_str = datetime.now().strftime("%H:%M:%S")
        live_w = weather_service.get_current_weather()

        nlp_res = ml_engine.classify_text(text)
        is_emergency = nlp_res.get('is_emergency', False)
        nlp_confidence = round(nlp_res.get('confidence', 0.0) * 100, 1)

        features = {
            'Temperature(F)': live_w.get('temperature_f', 75.0),
            'Humidity(%)': live_w.get('humidity_pct', 80.0),
            'Visibility(mi)': live_w.get('visibility_miles', 3.0),
            'Wind_Speed(mph)': live_w.get('wind_speed_mph', 8.0),
            'Precipitation(in)': live_w.get('precipitation_in', 0.0),
            'Traffic_Signal': 1, 'Junction': 1, 'Crossing': 1,
            'Is_Day': 1 if 6 <= datetime.now().hour <= 18 else 0,
            'Hour': datetime.now().hour, 'DayOfWeek': datetime.now().weekday(), 'Month': datetime.now().month,
        }
        rf_res = ml_engine.predict_incident(features)
        xgb_res = ml_engine.predict_severity(features)

        text_lower = text.lower()
        critical_words = ['fatal', 'fire', 'smoke', 'bleed', 'flipped', 'unconscious', 'pileup', 'trapped', 'head-on']
        if any(w in text_lower for w in critical_words):
            severity_level = 4
            severity_label = "Critical"
        elif is_emergency or xgb_res['severity_level'] >= 3:
            severity_level = 3
            severity_label = "Severe"
        else:
            severity_level = max(2, xgb_res['severity_level'])
            severity_label = xgb_res['severity_label']

        default_locations = [
            {'name': 'Connaught Place Radial 1', 'lat': 28.6315, 'lng': 77.2167},
            {'name': 'India Gate Roundabout', 'lat': 28.6129, 'lng': 77.2295},
            {'name': 'Barakhamba Road', 'lat': 28.6295, 'lng': 77.2285},
            {'name': 'Lodhi Road Junction', 'lat': 28.5890, 'lng': 77.2210},
        ]
        target_loc = random.choice(default_locations)
        final_lat = round(float(lat) if lat is not None else target_loc['lat'], 5)
        final_lng = round(float(lng) if lng is not None else target_loc['lng'], 5)
        final_road = road if road else target_loc['name']

        inc_id = f"INC-SOS-{int(time.time()) % 10000:04d}"
        lstm_speed = self._refresh_corridor_forecasts()

        new_inc = {
            'id': inc_id,
            'type': 'Citizen SOS Emergency',
            'severity': severity_level,
            'severity_label': severity_label,
            'lat': final_lat,
            'lng': final_lng,
            'road': final_road,
            'description': f"SOS Bystander: \"{text[:75]}\" | NLP Urgency: {nlp_confidence}% ({nlp_res.get('reason', 'tfidf')})",
            'timestamp': now_str,
            'status': 'Active',
            'source': 'citizen_sos_nlp',
            'ml_metadata': {
                'rf_confidence': round(rf_res['confidence'] * 100, 1),
                'xgb_severity': severity_label,
                'predicted_speed_15m': lstm_speed,
                'nlp_emergency_flag': is_emergency,
                'nlp_confidence': nlp_confidence,
                'nlp_reason': nlp_res.get('reason'),
                'nlp_raw_text': text,
            },
        }

        save_incident(new_inc)
        self.incidents.insert(0, new_inc)
        self.stream_metrics['active_incidents'] = len(self.incidents)
        self.active_diversion = delhi_router.compute_diversion_corridor(final_lat, final_lng, predicted_speed_kmh=lstm_speed)

        self.events_log.insert(0, {
            'id': f"EVT-{len(self.events_log)+1:03d}",
            'time': now_str,
            'type': 'CITIZEN_SOS',
            'title': f"EMERGENCY SOS INJECTED: {severity_label.upper()}",
            'desc': f"{final_road} - \"{text[:50]}...\" (NLP: {nlp_confidence}%)",
            'highlight': True,
        })
        self.events_log = self.events_log[:50]

        dispatch_result = None
        if auto_dispatch:
            selection = self.select_best_ambulance(final_lat, final_lng, lstm_speed)
            dispatch_result = self.dispatch_ambulance(
                ambulance_id=selection['ambulance']['id'],
                incident_id=inc_id,
                dest_lat=final_lat,
                dest_lng=final_lng,
            )

        return {
            'status': 'success',
            'incident': new_inc,
            'dispatch': dispatch_result,
        }

    async def start(self):
        """Continuous stream loop driving YOLO frames, corridor updates, Kafka publishing & WS broadcast."""
        self.is_running = True
        print("[*] CityPulse Stream Engine started.")
        event_counter = 1

        while self.is_running:
            try:
                start_t = time.perf_counter()
                now_str = datetime.now().strftime("%H:%M:%S")
                now_iso = datetime.now().isoformat()

                # 1. Process next CCTV frame (respects pause/step mode automatically)
                cctv_data = yolo_cctv_analyzer.process_next_frame()

                # 2. Advance ambulance fleet kinematics
                for amb in self.ambulances:
                    if amb['status'] == 'Dispatched' and amb.get('route_coords'):
                        route = amb['route_coords']
                        curr_idx = amb.get('route_idx', 0)
                        if curr_idx < len(route) - 1:
                            amb['route_idx'] += 1
                            next_pt = route[amb['route_idx']]
                            amb['lat'] = next_pt[0]
                            amb['lng'] = next_pt[1]
                            rem_pts = len(route) - amb['route_idx']
                            amb['eta'] = f"{max(0.5, round(rem_pts * 0.15, 1))} min"
                        else:
                            amb['status'] = 'On Scene'
                            amb['eta'] = 'On Scene'
                    elif amb['status'] == 'Patrolling':
                        amb['lat'] += (random.random() - 0.5) * 0.0003
                        amb['lng'] += (random.random() - 0.5) * 0.0003

                # 3. Fetch live Delhi weather & refresh corridor LSTM forecasts
                live_w = weather_service.get_current_weather()
                lstm_speed = self._refresh_corridor_forecasts()
                self.stream_metrics['weather_temp_c'] = live_w['temperature_c']
                self.stream_metrics['cctv_fps'] = cctv_data.get('fps', 0.0)

                # 4. Prepare multi-modal telemetry packets for Apache Kafka + Spark
                cctv_event = {
                    'event_id': f"cctv-{event_counter}",
                    'camera_id': 'CAM-DEL-IG-01',
                    'video_file': cctv_data.get('video_file'),
                    'frame_num': cctv_data.get('frame_num', 0),
                    'lat': 28.6129,
                    'lng': 77.2295,
                    'road': 'India Gate C-Hexagon (Recorded CCTV Replay)',
                    'vehicles_detected': cctv_data.get('vehicles_detected', 0),
                    'anomaly_score': float(cctv_data.get('anomaly_score', 0.15)),
                    'collision_flag': bool(cctv_data.get('collision_flag', False)),
                    'inference_ms': cctv_data.get('inference_ms', 0.0),
                    'timestamp': now_iso,
                }
                weather_event = {
                    'event_id': f"weather-{event_counter}",
                    'station_id': 'OPEN_METEO_DELHI',
                    'lat': 28.6129,
                    'lng': 77.2295,
                    'timestamp': now_iso,
                    'temperature_f': live_w['temperature_f'],
                    'humidity_pct': live_w['humidity_pct'],
                    'visibility_mi': live_w['visibility_miles'],
                    'wind_speed_mph': live_w['wind_speed_mph'],
                    'precipitation_in': live_w['precipitation_in'],
                }
                top_corridor = self.corridor_delays[0] if self.corridor_delays else {'corridor': 'India Gate C-Hexagon', 'current_kmh': 35.0, 'lat': 28.6129, 'lng': 77.2295}
                sensor_event = {
                    'event_id': f"sensor-{event_counter}",
                    'sensor_id': 'LOOP-SIM-DEL-01',
                    'corridor': top_corridor['corridor'],
                    'lat': top_corridor.get('lat', 28.6129),
                    'lng': top_corridor.get('lng', 77.2295),
                    'observed_speed_kmh': float(top_corridor['current_kmh']),
                    'lstm_forecast_kmh': float(lstm_speed),
                    'speed_drop_pct': round(max(0.0, (48.0 - float(top_corridor['current_kmh'])) / 48.0 * 100), 1),
                    'source_type': 'simulated_corridor_telemetry',
                    'timestamp': now_iso,
                }
                is_siren = any(a['status'] == 'Dispatched' for a in self.ambulances)
                is_crash_audio = bool(cctv_data.get('collision_flag', False))
                audio_event = {
                    'event_id': f"audio-{event_counter}",
                    'mic_id': 'MIC-SIM-IG-01',
                    'location': 'India Gate C-Hexagon',
                    'timestamp': now_iso,
                    'ambient_db': round(random.uniform(62.0, 69.0), 1),
                    'peak_db': 96.4 if is_crash_audio else (88.2 if is_siren else round(random.uniform(65.0, 74.0), 1)),
                    'peak_freq_hz': 2450.0 if is_crash_audio else (1180.0 if is_siren else 520.0),
                    'acoustic_signature': 'SIM_CRASH_DECEL' if is_crash_audio else ('SIM_SIREN_WAIL' if is_siren else 'SIM_URBAN_FLOW'),
                    'siren_detected': is_siren,
                    'anomaly_flag': is_crash_audio,
                    'source_type': 'simulated_acoustic_telemetry',
                }
                gps_event = {
                    'event_id': f"gps-{event_counter}",
                    'fleet_size': len(self.ambulances),
                    'dispatched_units': sum(1 for a in self.ambulances if a['status'] == 'Dispatched'),
                    'units': [{'id': a['id'], 'lat': round(a['lat'], 5), 'lng': round(a['lng'], 5), 'status': a['status']} for a in self.ambulances],
                    'source_type': 'simulated_ambulance_fleet',
                    'timestamp': now_iso,
                }

                # Publish to genuine Kafka if enabled & reachable
                broker_published = kafka_bridge.publish('cctv-events', cctv_event['camera_id'], cctv_event)
                if broker_published:
                    kafka_bridge.publish('weather-events', weather_event['station_id'], weather_event)
                    kafka_bridge.publish('sensor-events', sensor_event['sensor_id'], sensor_event)
                    kafka_bridge.publish('audio-events', audio_event['mic_id'], audio_event)
                    kafka_bridge.publish('gps-events', 'FLEET-DEL', gps_event)

                self.stream_metrics['kafka_connected'] = kafka_bridge.connected
                self.stream_metrics['kafka_published'] = kafka_bridge.messages_published
                self.stream_metrics['kafka_consumed'] = kafka_bridge.messages_consumed

                # Local fallback only triggers incident directly when broker isn't carrying the decision loop
                if not broker_published:
                    self._create_video_candidate(cctv_data, live_w, 'recorded_video_replay')

                elapsed = (time.perf_counter() - start_t) * 1000
                self.stream_metrics['events_processed'] += 1
                self.stream_metrics['ml_latency_ms'] = round(elapsed, 1)
                self.stream_metrics['active_incidents'] = len(self.incidents)

                # Expose current observation payloads (preserving live Spark fused payload once populated)
                prev_fused = self.latest_kafka_payloads.get('fused-events')
                if not prev_fused or prev_fused.get('transport') == 'waiting_for_spark':
                    prev_fused = {
                        'topic': 'fused-events',
                        'transport': 'waiting_for_spark',
                        'kafka_connected': False,
                        'partition': None,
                        'offset': None,
                        'status': 'Start Spark Structured Streaming to populate joined vectors.',
                    }

                self.latest_kafka_payloads = {
                    'cctv-events': {'topic': 'cctv-events', 'transport': 'local_direct_replay', 'kafka_connected': False, 'partition': None, 'offset': None, **cctv_event},
                    'gps-events': {'topic': 'gps-events', 'transport': 'simulated_fleet_state', 'kafka_connected': False, 'partition': None, 'offset': None, **gps_event},
                    'weather-events': {'topic': 'weather-events', 'transport': 'direct_open_meteo_request', 'kafka_connected': False, 'partition': None, 'offset': None, **weather_event},
                    'sensor-events': {'topic': 'sensor-events', 'transport': 'simulated_corridor_telemetry', 'kafka_connected': False, 'partition': None, 'offset': None, **sensor_event},
                    'audio-events': {'topic': 'audio-events', 'transport': 'simulated_acoustic_telemetry', 'kafka_connected': False, 'partition': None, 'offset': None, **audio_event},
                    'fused-events': prev_fused,
                }
                for topic, meta in self._broker_metadata.items():
                    if topic in self.latest_kafka_payloads:
                        self.latest_kafka_payloads[topic].update(meta)

                # 5. Broadcast full telemetry state via WebSocket
                await ws_manager.broadcast({
                    'type': 'TELEMETRY_SNAPSHOT',
                    'timestamp': now_str,
                    'ambulances': self.ambulances,
                    'incidents': self.incidents,
                    'events': self.events_log,
                    'metrics': self.stream_metrics,
                    'cctv_analysis': cctv_data,
                    'active_diversion': self.active_diversion,
                    'intersection_state': self.intersection_state,
                    'corridor_delays': self.corridor_delays,
                    'prediction_curve': self.prediction_curve,
                })

                event_counter += 1
                await asyncio.sleep(2.5)
            except Exception as e:
                print(f"[!] Error in CityPulse stream loop: {e}")
                await asyncio.sleep(2.0)


# Global singleton
stream_engine = CityPulseStreamEngine()
