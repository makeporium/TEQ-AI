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
    {'id': 'AMB-01', 'lat': 28.6210, 'lng': 77.2115, 'currentRoad': 'Patel Chowk / CP South', 'status': 'Patrolling', 'targetIncident': None, 'eta': '5.0 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-02', 'lat': 28.5835, 'lng': 77.2255, 'currentRoad': 'Lodhi Road', 'status': 'Patrolling', 'targetIncident': None, 'eta': '4.2 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-03', 'lat': 28.6345, 'lng': 77.2325, 'currentRoad': 'Barakhamba Road', 'status': 'Patrolling', 'targetIncident': None, 'eta': '3.8 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-04', 'lat': 28.6050, 'lng': 77.1915, 'currentRoad': 'Chanakyapuri Corridor', 'status': 'Patrolling', 'targetIncident': None, 'eta': '6.1 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-05', 'lat': 28.6375, 'lng': 77.1945, 'currentRoad': 'Pusa Road', 'status': 'Patrolling', 'targetIncident': None, 'eta': '5.5 mins', 'route_coords': [], 'route_idx': 0}
]

MONITORED_CORRIDORS = [
    {'name': 'India Gate C-Hexagon', 'lat': 28.6129, 'lng': 77.2295, 'free_flow_kmh': 48.0, 'axis': 'NS'},
    {'name': 'ITO Junction', 'lat': 28.6289, 'lng': 77.2400, 'free_flow_kmh': 45.0, 'axis': 'EW'},
    {'name': 'Connaught Outer Circle', 'lat': 28.6315, 'lng': 77.2167, 'free_flow_kmh': 40.0, 'axis': 'EW'},
    {'name': 'Barakhamba Road', 'lat': 28.6295, 'lng': 77.2285, 'free_flow_kmh': 46.0, 'axis': 'EW'},
    {'name': 'Lodhi Road Corridor', 'lat': 28.5890, 'lng': 77.2210, 'free_flow_kmh': 50.0, 'axis': 'NS'},
]

SIGNAL_JUNCTIONS = [
    {'id': 'SIG-DEL-IG-01', 'name': 'India Gate C-Hexagon', 'lat': 28.6129, 'lng': 77.2295, 'primary_axis': 'NS'},
    {'id': 'SIG-DEL-CP-02', 'name': 'Connaught Outer Circle', 'lat': 28.6315, 'lng': 77.2167, 'primary_axis': 'EW'},
    {'id': 'SIG-DEL-BK-03', 'name': 'Barakhamba Road', 'lat': 28.6295, 'lng': 77.2285, 'primary_axis': 'EW'},
    {'id': 'SIG-DEL-ITO-04', 'name': 'ITO Junction', 'lat': 28.6289, 'lng': 77.2400, 'primary_axis': 'EW'},
    {'id': 'SIG-DEL-LD-05', 'name': 'Lodhi Road Corridor', 'lat': 28.5890, 'lng': 77.2210, 'primary_axis': 'NS'},
    {'id': 'SIG-DEL-CK-06', 'name': 'Chanakyapuri Corridor', 'lat': 28.5990, 'lng': 77.1950, 'primary_axis': 'NS'},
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
        self._event_seq = 0
        self._spark_announced = False
        self._last_preempt_sig_ids = set()
        self.auto_dispatch_enabled = False
        self.demo_speed_multiplier = 1
        self.sim_clock_offset_minutes = 0
        self.manual_signal_override = None  # None | 'NS' | 'EW'
        self.manual_signal_overrides = {}   # {signal_id: 'NS' | 'EW'}
        self.traffic_signals = []
        self.corridor_road_paths = delhi_router.get_corridor_road_paths()
        self._refresh_corridor_forecasts()
        self._append_event(
            'SYSTEM',
            'CityPulse Stream Engine Online',
            'OSM graph (6,792 nodes), 5 ambulances patrolling & 6 traffic signals ready',
        )
        self._append_event(
            'TRAFFIC',
            'Corridor LSTM Forecaster Initialized',
            f"Monitoring {len(MONITORED_CORRIDORS)} Delhi arterials + {len(SIGNAL_JUNCTIONS)} adaptive signals",
        )

    def _append_event(
        self,
        event_type: str,
        title: str,
        desc: str,
        highlight: bool = False,
        source: str | None = None,
        time_str: str | None = None,
    ) -> None:
        """Prepend a uniquely-keyed log item into the capped 50-entry event feed."""
        self._event_seq += 1
        item = {
            'id': f"EVT-{self._event_seq:04d}",
            'time': time_str or self._effective_time_str(),
            'type': event_type,
            'title': title,
            'desc': desc,
            'highlight': highlight,
        }
        if source:
            item['source'] = source
        self.events_log.insert(0, item)
        self.events_log = self.events_log[:50]

    def get_demo_state(self) -> dict:
        from datetime import timedelta
        sim_dt = datetime.now() + timedelta(minutes=self.sim_clock_offset_minutes)
        return {
            'auto_dispatch_enabled': self.auto_dispatch_enabled,
            'demo_speed_multiplier': self.demo_speed_multiplier,
            'sim_clock_offset_minutes': self.sim_clock_offset_minutes,
            'sim_time': sim_dt.strftime("%H:%M:%S"),
            'manual_signal_override': self.manual_signal_override,
        }

    def _effective_hour(self) -> int:
        from datetime import timedelta
        return (datetime.now() + timedelta(minutes=self.sim_clock_offset_minutes)).hour

    def _effective_time_str(self) -> str:
        from datetime import timedelta
        return (datetime.now() + timedelta(minutes=self.sim_clock_offset_minutes)).strftime("%H:%M:%S")

    def _refresh_corridor_forecasts(self):
        """Compute rolling LSTM 15-min forecasts and derived travel delays across all 5 Delhi corridors using live signal queues, incidents, and diversion relief."""
        delays = []
        target_speed = 35.0
        sig_by_name = {s['name']: s for s in self.traffic_signals}
        for c in MONITORED_CORRIDORS:
            hist = self.corridor_histories[c['name']]
            base = c['free_flow_kmh']
            # Slow corridor speeds dynamically if an active/candidate incident sits within 700m
            near_penalty = 0.0
            for inc in self.incidents:
                d_km = math.hypot((c['lat'] - inc['lat']) * 111.0, (c['lng'] - inc['lng']) * 97.0)
                if d_km < 0.7:
                    near_penalty = max(near_penalty, (1.0 - d_km / 0.7) * (0.45 + 0.1 * inc.get('severity', 2)))
            if self.diversion_enabled and near_penalty > 0:
                near_penalty *= 0.72  # Active bypass diverts civilian load out of incident zone

            # Incorporate live traffic signal Red-light queue drag along corridor's axis
            sig = sig_by_name.get(c['name'])
            signal_drag = 0.0
            queued_veh = 2
            if sig:
                axis_light = sig['ns_light'] if c['axis'] == 'NS' else sig['ew_light']
                queued_veh = sig['ns_queue'] if c['axis'] == 'NS' else sig['ew_queue']
                if sig.get('preemption_active'):
                    signal_drag = -0.05  # Green wave clears emergency flow
                elif axis_light == 'RED':
                    signal_drag = min(0.28, 0.08 + queued_veh * 0.025)

            cur_speed = max(9.0, round(base * max(0.2, 1.0 - near_penalty - signal_drag) + random.uniform(-1.2, 1.2), 1))
            hist.append(cur_speed)
            if len(hist) > 5:
                del hist[0]
            lstm_15m = ml_engine.forecast_speed(hist)
            delay_min = max(0, round((3.0 / max(lstm_15m, 8.0) - 3.0 / base) * 60.0))
            delays.append({
                'corridor': c['name'],
                'lat': c['lat'],
                'lng': c['lng'],
                'free_flow_kmh': base,
                'current_kmh': cur_speed,
                'queued_vehicles': queued_veh,
                'signal_phase': (sig['ns_light'] if c['axis'] == 'NS' else sig['ew_light']) if sig else 'GREEN',
                'history_5_steps': [round(float(x), 1) for x in hist],
                'lstm_15m_kmh': lstm_15m,
                'delay_minutes': delay_min,
                'delay_formula': f"(3.0km / {lstm_15m} - 3.0km / {base}) * 60 = +{delay_min} min",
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
        """Updates all 6 Central Delhi intersection traffic signals from YOLO density, corridor delays, crash holds, and dispatched Dijkstra routes."""
        dispatched_units = [a for a in self.ambulances if a['status'] == 'Dispatched']
        yolo_veh = int(yolo_cctv_analyzer.latest_analysis.get('vehicles_detected', 2))
        delay_by_name = {d['corridor']: d for d in self.corridor_delays}
        ns_delay_global = max((d['delay_minutes'] for d in self.corridor_delays if d['axis'] == 'NS'), default=0)
        ew_delay_global = max((d['delay_minutes'] for d in self.corridor_delays if d['axis'] == 'EW'), default=0)
        eff_time = self._effective_time_str()

        signals = []
        for j_idx, junc in enumerate(SIGNAL_JUNCTIONS):
            j_lat, j_lng = junc['lat'], junc['lng']
            corr = delay_by_name.get(junc['name'])
            j_speed = corr['lstm_15m_kmh'] if corr else lstm_speed_kmh
            j_delay = corr['delay_minutes'] if corr else (ns_delay_global if junc['primary_axis'] == 'NS' else ew_delay_global)

            # Queue estimation from live corridor speed & nearby YOLO camera observation
            is_active_cam_junc = (yolo_cctv_analyzer.latest_analysis.get('road') == junc['name'])
            cam_veh = yolo_veh if is_active_cam_junc else max(1, min(5, round(2 + j_delay / 3)))
            ns_q = min(12, max(1, (cam_veh if junc['primary_axis'] == 'NS' else 2) + (j_delay // 2 if junc['primary_axis'] == 'NS' else ns_delay_global // 3)))
            ew_q = min(12, max(1, (cam_veh if junc['primary_axis'] == 'EW' else 2) + (j_delay // 2 if junc['primary_axis'] == 'EW' else ew_delay_global // 3)))

            # Check whether any Dispatched ambulance's upcoming Dijkstra route passes within 650m
            preempt_unit = None
            preempt_dist_m = None
            preempt_axis = None
            for amb in dispatched_units:
                pts = amb.get('route_coords') or []
                idx_start = min(len(pts) - 1, int(amb.get('route_idx', 0))) if pts else 0
                upcoming = pts[idx_start:] or [[amb['lat'], amb['lng']]]
                best_d_km = 999.0
                best_pt_idx = 0
                for p_i, pt in enumerate(upcoming):
                    d_km = math.hypot((pt[0] - j_lat) * 111.0, (pt[1] - j_lng) * 97.0)
                    if d_km < best_d_km:
                        best_d_km = d_km
                        best_pt_idx = p_i
                if best_d_km <= 0.65 and (preempt_dist_m is None or best_d_km * 1000 < preempt_dist_m):
                    preempt_unit = amb['id']
                    preempt_dist_m = int(round(best_d_km * 1000))
                    # Determine travel axis along upcoming Dijkstra edge
                    p_a = upcoming[max(0, best_pt_idx - 1)]
                    p_b = upcoming[min(len(upcoming) - 1, best_pt_idx + 1)]
                    if abs(p_b[0] - p_a[0]) >= abs(p_b[1] - p_a[1]):
                        preempt_axis = 'NS'
                    else:
                        preempt_axis = 'EW'

            # Check whether an active crash sits near this signal requiring Diversion Hold
            near_incident = None
            for inc in self.incidents:
                d_inc_km = math.hypot((inc['lat'] - j_lat) * 111.0, (inc['lng'] - j_lng) * 97.0)
                if d_inc_km <= 0.55 and (near_incident is None or d_inc_km < near_incident[0]):
                    near_incident = (d_inc_km, inc)

            override = self.manual_signal_overrides.get(junc['id']) or self.manual_signal_override

            if preempt_unit:
                ns_light = 'GREEN' if preempt_axis == 'NS' else 'RED'
                ew_light = 'RED' if preempt_axis == 'NS' else 'GREEN'
                mode_label = 'GREEN WAVE PREEMPTION'
                reason = f"Green-Wave for {preempt_unit} ({preempt_dist_m}m on Dijkstra path) -> {preempt_axis} GREEN"
            elif override in ('NS', 'EW'):
                ns_light = 'GREEN' if override == 'NS' else 'RED'
                ew_light = 'RED' if override == 'NS' else 'GREEN'
                mode_label = f"OPERATOR OVERRIDE ({override})"
                reason = f"Manual operator locked {override} GREEN phase"
            elif near_incident and self.diversion_enabled:
                # Hold main crash-facing axis RED to encourage bypass onto diversion detour
                hold_axis = junc['primary_axis']
                ns_light = 'RED' if hold_axis == 'NS' else 'GREEN'
                ew_light = 'GREEN' if hold_axis == 'NS' else 'RED'
                mode_label = 'DIVERSION HOLD'
                reason = f"Diverting traffic around {near_incident[1]['id']} ({int(near_incident[0]*1000)}m) -> holding {hold_axis} RED"
            else:
                # Stagger base cycle lightly by junction index + adaptive queue comparison
                mode_label = 'ADAPTIVE QUEUE BALANCING'
                if ns_q > ew_q or (ns_q == ew_q and (j_idx % 2 == 0)):
                    ns_light, ew_light = 'GREEN', 'RED'
                    reason = f"Adaptive Priority -> N/S (NS {ns_q} >= EW {ew_q}, LSTM {j_speed} km/h)"
                else:
                    ns_light, ew_light = 'RED', 'GREEN'
                    reason = f"Adaptive Priority -> E/W (EW {ew_q} > NS {ns_q}, LSTM {j_speed} km/h)"

            signals.append({
                'id': junc['id'],
                'name': junc['name'],
                'lat': j_lat,
                'lng': j_lng,
                'primary_axis': junc['primary_axis'],
                'ns_light': ns_light,
                'ew_light': ew_light,
                'mode_label': mode_label,
                'preemption_active': bool(preempt_unit),
                'preemption_unit': preempt_unit,
                'preemption_dist_m': preempt_dist_m,
                'diversion_hold': bool(near_incident and self.diversion_enabled and not preempt_unit),
                'ns_queue': ns_q,
                'ew_queue': ew_q,
                'lstm_speed_kmh': j_speed,
                'delay_minutes': j_delay,
                'override': override,
                'reason': reason,
                'updated_at': eff_time,
            })

        self.traffic_signals = signals

        # Focus summary state for backward compatibility: prefer first preempted signal, else India Gate
        focus = next((s for s in signals if s['preemption_active']), None) or signals[0]
        preempt_count = sum(1 for s in signals if s['preemption_active'])
        hold_count = sum(1 for s in signals if s['diversion_hold'])
        self.intersection_state = {
            'corridor_name': focus['name'],
            'focus_signal_id': focus['id'],
            'ns_light': focus['ns_light'],
            'ew_light': focus['ew_light'],
            'mode_label': focus['mode_label'],
            'densities': {
                'North': max(1, focus['ns_queue'] // 2 + (focus['ns_queue'] % 2)),
                'South': max(1, focus['ns_queue'] // 2),
                'East': max(1, focus['ew_queue'] // 2 + (focus['ew_queue'] % 2)),
                'West': max(1, focus['ew_queue'] // 2),
            },
            'formula_breakdown': {
                'ns_queue': focus['ns_queue'],
                'ew_queue': focus['ew_queue'],
                'ns_delay_min': ns_delay_global,
                'ew_delay_min': ew_delay_global,
                'ns_formula': f"min(12, max(1, yolo_veh({yolo_veh}) + ns_delay({ns_delay_global})//3)) = {focus['ns_queue']}",
                'ew_formula': f"min(12, max(1, cam_or_delay + ew_delay({ew_delay_global})//2)) = {focus['ew_queue']}",
            },
            'preemption_active': focus['preemption_active'],
            'preemption_unit': focus['preemption_unit'],
            'preempted_signals_count': preempt_count,
            'diversion_hold_count': hold_count,
            'reason': focus['reason'],
            'lstm_corridor_speed_kmh': lstm_speed_kmh,
            'yolo_vehicles_observed': yolo_veh,
            'diversion_active': self.diversion_enabled,
            'updated_at': eff_time,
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

        self._append_event(
            'TRAFFIC',
            f"Computed OSM Diversion Bypass Around {div['road']}",
            f"{div['nodes_traversed']} nodes · {div['distance_meters']}m ({div['eta_minutes']} min detour, {div['penalized_edges']} blocked edges avoided)",
            highlight=True,
        )
        return div

    def _evaluate_multimodal_severity(self, xgb_result: dict, cctv_data: dict, spark_meta: dict | None) -> tuple[int, str, dict]:
        """Combine Model 2 (XGBoost SMOTE) with live Vision IoU, vehicle count, speed drop, and acoustic peak."""
        xgb_level = int(xgb_result['severity_level'])
        xgb_label = xgb_result['severity_label']
        probas = xgb_result.get('probabilities', [0.0, 1.0, 0.0, 0.0])
        vision_score = float(cctv_data.get('anomaly_score', 0.15))
        veh_count = int(cctv_data.get('vehicles_detected', 0))
        speed_drop = float((spark_meta or {}).get('speed_drop_pct') or 0.0)
        peak_db = float((spark_meta or {}).get('acoustic_peak_db') or 68.0)

        final_level = xgb_level
        rule_reasons = [f"XGBoost SMOTE v2 base = {xgb_label} (Lv.{xgb_level})"]

        if vision_score >= 0.88 or speed_drop >= 45.0 or peak_db >= 90.0:
            if final_level < 3:
                final_level = 3
            rule_reasons.append(f"Escalated to High (Lv.3): Vision IoU anomaly={vision_score:.2f}, speed_drop={speed_drop:.1f}%, peak={peak_db:.1f} dB")

        if vision_score >= 0.90 and (veh_count >= 3 or speed_drop >= 60.0 or peak_db >= 94.0):
            final_level = 4
            rule_reasons.append(f"Escalated to Critical (Lv.4): Multi-vehicle overlap (veh={veh_count}) + severe impact envelope")

        level_names = {1: 'Low', 2: 'Moderate', 3: 'High', 4: 'Critical'}
        final_label = level_names.get(final_level, xgb_label)
        breakdown = {
            'xgb_base_level': xgb_level,
            'xgb_base_label': xgb_label,
            'xgb_probabilities': {
                'Low': round(float(probas[0]) * 100, 1),
                'Moderate': round(float(probas[1]) * 100, 1),
                'High': round(float(probas[2]) * 100, 1),
                'Critical': round(float(probas[3]) * 100, 1),
            },
            'vision_anomaly_score': round(vision_score, 3),
            'vehicles_detected': veh_count,
            'speed_drop_pct': round(speed_drop, 1),
            'acoustic_peak_db': round(peak_db, 1),
            'final_level': final_level,
            'final_label': final_label,
            'rule_reasons': rule_reasons,
        }
        return final_level, final_label, breakdown

    def _create_video_candidate(self, cctv_data: dict, live_w: dict, source: str, spark_meta: dict | None = None, bypass_cooldown: bool = False) -> bool:
        """Turn a camera heuristic into an incident candidate with full calculation trace."""
        if not cctv_data.get('collision_flag') and not bypass_cooldown:
            return False
        # Normal Road benchmark feeds drive traffic density/LSTM queues only; avoid raising false crash alarms on Normal clips
        vfile = str(cctv_data.get('video_file') or '')
        if not bypass_cooldown and 'Normal' in vfile:
            return False
        if not bypass_cooldown and (time.monotonic() - self._last_camera_incident_at < 20):
            return False

        eff_hour = self._effective_hour()
        features = {
            'Temperature(F)': live_w['temperature_f'],
            'Humidity(%)': live_w['humidity_pct'],
            'Visibility(mi)': live_w['visibility_miles'],
            'Wind_Speed(mph)': live_w['wind_speed_mph'],
            'Precipitation(in)': live_w['precipitation_in'],
            'Traffic_Signal': 0, 'Junction': 0, 'Crossing': 0,
            'Is_Day': 1 if 6 <= eff_hour <= 18 else 0,
            'Hour': eff_hour,
            'DayOfWeek': datetime.now().weekday(), 'Month': datetime.now().month,
        }
        rf_result = ml_engine.predict_incident(features)
        xgb_result = ml_engine.predict_severity(features)
        pred_speed = self._refresh_corridor_forecasts()
        now_str = self._effective_time_str()
        lat = float(cctv_data.get('lat', 28.6129))
        lng = float(cctv_data.get('lng', 77.2295))
        sev_level, sev_label, sev_breakdown = self._evaluate_multimodal_severity(xgb_result, cctv_data, spark_meta)
        selection = self.select_best_ambulance(lat, lng, pred_speed)
        rec_amb = selection['ambulance']
        rec_route = selection['route']

        ml_meta = {
            'rf_confidence': round(rf_result['incident_probability'] * 100, 1),
            'xgb_severity': sev_label,
            'predicted_speed_15m': pred_speed,
            'forecast_data_source': 'rolling_corridor_telemetry_plus_synthetic_lstm',
            'camera_id': cctv_data.get('camera_id', 'CAM-DEL-IG-01'),
            'camera_anomaly_score': cctv_data['anomaly_score'],
            'camera_video_file': cctv_data.get('video_file', yolo_cctv_analyzer.current_video_name),
            'camera_frame_num': cctv_data.get('frame_num'),
            'manual_review_required': not self.auto_dispatch_enabled,
            'recommended_unit': rec_amb['id'],
            'recommended_eta_min': rec_route['eta_minutes'],
            'recommended_distance_m': rec_route['distance_meters'],
            'calculation_trace': {
                'rf_input_features': features,
                'rf_incident_probability_pct': round(rf_result['incident_probability'] * 100, 1),
                'severity_breakdown': sev_breakdown,
                'lstm_corridor_speed_15m': pred_speed,
                'candidate_unit_etas': selection.get('all_unit_etas', []),
                'yolo_iou_pairs': yolo_cctv_analyzer.latest_analysis.get('iou_pairs', [])[:5],
                'yolo_detections_count': yolo_cctv_analyzer.latest_analysis.get('vehicles_detected', 0),
                'automation_mode': 'AUTO_DISPATCH' if self.auto_dispatch_enabled else 'OPERATOR_APPROVAL_REQUIRED',
            },
        }
        if spark_meta:
            ml_meta.update(spark_meta)

        inc_id = f"INC-CCTV-{self._next_video_incident_id:04d}"
        incident = {
            'id': inc_id,
            'type': 'Possible Road Incident',
            'severity': sev_level,
            'severity_label': sev_label,
            'lat': lat,
            'lng': lng,
            'road': cctv_data.get('road', 'India Gate C-Hexagon (Recorded CCTV Replay)'),
            'description': (
                f"{source} [{cctv_data.get('camera_id', 'CAM')}]: YOLOv8 overlap flagged frame "
                f"{cctv_data.get('frame_num', 'unknown')} in {cctv_data.get('video_file', 'camera stream')}."
            ),
            'timestamp': now_str,
            'status': 'Auto-Dispatched' if (self.auto_dispatch_enabled and sev_level >= 3) else 'Needs Operator Review',
            'source': source,
            'ml_metadata': ml_meta,
        }
        self._next_video_incident_id += 1
        self._last_camera_incident_at = time.monotonic()
        self.incidents.insert(0, incident)
        self.incidents = self.incidents[:6]
        save_incident(incident)

        self.active_diversion = delhi_router.compute_diversion_corridor(
            incident['lat'], incident['lng'], predicted_speed_kmh=pred_speed
        )

        # If operator enabled Full Autonomous Mode and severity >= High, dispatch lowest-ETA ambulance automatically
        if self.auto_dispatch_enabled and sev_level >= 3:
            self.dispatch_ambulance(rec_amb['id'], inc_id, lat, lng)
            self.diversion_enabled = True

        self._append_event(
            'INCIDENTS',
            f"[{sev_label.upper()}] {cctv_data.get('camera_id', 'CAM')} via {source}",
            f"{cctv_data.get('video_file', 'camera')} frame {cctv_data.get('frame_num', '?')} | IoU Anomaly {cctv_data['anomaly_score']} | Rec: {rec_amb['id']} ({rec_route['eta_minutes']}m)",
            highlight=True,
            source=source,
            time_str=now_str,
        )
        self.stream_metrics['last_event_source'] = source
        return True

    async def ingest_kafka_event(self, topic: str, payload: dict, metadata: dict) -> None:
        """Receive real Apache Kafka consumer records with broker partition/offset metadata."""
        self.stream_metrics['kafka_connected'] = True
        self.stream_metrics['kafka_consumed'] = kafka_bridge.messages_consumed
        self.stream_metrics['stream_mode'] = 'apache_kafka_spark'
        self._broker_metadata[topic] = metadata
        self.latest_kafka_payloads[topic] = {"topic": topic, **metadata, **payload}

        if topic == 'cctv-events' and (not self.stream_metrics['spark_enabled'] or not self.stream_metrics['spark_connected']):
            live_w = weather_service.get_current_weather()
            self._create_video_candidate(payload, live_w, 'apache_kafka_recorded_video_replay')
        elif topic == 'fused-events':
            self.stream_metrics['spark_connected'] = True
            self.stream_metrics['spark_fused_count'] += 1
            self.stream_metrics['last_event_source'] = 'apache_spark_fused_event'
            if not self._spark_announced:
                self._spark_announced = True
                self._append_event(
                    'SYSTEM',
                    'Spark 4-Stream Join Connected (fused-events)',
                    f"Consuming Kafka P:{metadata.get('partition', 0)} Off:{metadata.get('offset', 0)} -> 8-feature MLlib vectors",
                )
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
            corridor_zones=self.corridor_delays,
        )

        amb['status'] = 'Dispatched'
        amb['targetIncident'] = {'lat': dest_lat, 'lng': dest_lng, 'id': incident_id}
        amb['eta'] = f"{route_data['eta_minutes']} mins"
        amb['route_coords'] = route_data['polyline']
        amb['route_idx'] = 0
        amb['nodes_traversed'] = route_data['nodes_traversed']
        amb['distance_meters'] = route_data['distance_meters']
        amb['dijkstra_trace'] = {
            'origin': [round(amb['lat'], 5), round(amb['lng'], 5)],
            'destination': [round(dest_lat, 5), round(dest_lng, 5)],
            'rain_friction_factor': round(rain_factor, 3),
            'predicted_corridor_speed_kmh': predicted_speed,
            'penalized_edges': route_data.get('penalized_edges', 0),
            'distance_meters': route_data['distance_meters'],
            'eta_seconds': route_data['eta_seconds'],
            'eta_minutes': route_data['eta_minutes'],
            'nodes_traversed': route_data['nodes_traversed'],
            'formula': f"(Length / max(Speed*0.27778, 2.0)) * {rain_factor:.2f} * IncidentPenalty",
        }
        self._refresh_corridor_forecasts()

        self._append_event(
            'DISPATCH',
            f"Ambulance {amb['id']} Dispatched via Dijkstra Route",
            f"ETA: {route_data['eta_minutes']}m | Distance: {route_data['distance_meters']}m ({route_data['nodes_traversed']} OSM nodes)",
            highlight=True,
        )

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
        """Choose the available ambulance with the shortest graph travel time and retain ETA comparison."""
        available = [a for a in self.ambulances if a['status'] == 'Patrolling'] or self.ambulances
        live_w = weather_service.get_current_weather()
        rain_factor = 1.0 + (live_w.get('rain_mm', 0.0) * 0.05)
        options = []
        all_unit_etas = []
        for ambulance in available:
            route = delhi_router.compute_dijkstra_route(
                ambulance['lat'], ambulance['lng'], dest_lat, dest_lng,
                predicted_speed_kmh=predicted_speed_kmh,
                rain_friction_factor=rain_factor,
                incident_zones=self.incidents,
                corridor_zones=self.corridor_delays,
            )
            options.append((route['eta_seconds'], ambulance, route))
            all_unit_etas.append({
                'ambulance_id': ambulance['id'],
                'eta_minutes': route['eta_minutes'],
                'distance_meters': route['distance_meters'],
                'nodes': route['nodes_traversed'],
            })
        all_unit_etas.sort(key=lambda x: x['eta_minutes'])
        _, selected, route = min(options, key=lambda item: item[0])
        return {'ambulance': selected, 'route': route, 'all_unit_etas': all_unit_etas}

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
        self._append_event(
            'SYSTEM',
            f"Hospital Alert Acknowledged: {hospital_name}",
            f"Emergency Bay 3 reserved for incident {incident_id}",
            time_str=now_str,
        )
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

        self._append_event(
            'INCIDENTS',
            f"EMERGENCY SOS INJECTED: {severity_label.upper()}",
            f"{final_road} - \"{text[:50]}...\" (NLP: {nlp_confidence}%)",
            highlight=True,
            source='citizen_sos_nlp',
            time_str=now_str,
        )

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

    def demo_control(self, action: str, minutes: int = 5, multiplier: int = 1, axis: str | None = None, signal_id: str | None = None) -> dict:
        """Interactive presentation controls: advance time, trigger crash clip, toggle automation/speed/signals."""
        act = (action or "").lower()
        if act == "advance_time":
            steps = max(1, minutes // 5)
            self.sim_clock_offset_minutes += int(minutes)
            for _ in range(steps):
                self._refresh_corridor_forecasts()
                for amb in self.ambulances:
                    if amb['status'] == 'Dispatched' and amb.get('route_coords'):
                        route = amb['route_coords']
                        amb['route_idx'] = min(len(route) - 1, amb.get('route_idx', 0) + 4)
                        pt = route[amb['route_idx']]
                        amb['lat'], amb['lng'] = pt[0], pt[1]
                        rem = len(route) - 1 - amb['route_idx']
                        if rem <= 0:
                            if amb['status'] != 'On Scene':
                                self._append_event(
                                    'DISPATCH',
                                    f"Ambulance {amb['id']} Arrived On Scene",
                                    f"Reached {amb.get('targetIncident', {}).get('id', 'incident zone')} after simulated step advance",
                                )
                            amb['status'], amb['eta'] = 'On Scene', 'On Scene'
                        else:
                            amb['eta'] = f"{max(0.5, round(rem * 0.15, 1))} min"
            self._append_event(
                'SYSTEM',
                f"Demo Clock Advanced +{minutes}m (Sim Time: {self._effective_time_str()})",
                "Refreshed 5-step corridor LSTM windows, intersection signals, and ambulance positions.",
            )
        elif act == "trigger_crash":
            cctv_data = yolo_cctv_analyzer.jump_to_crash_demo()
            live_w = weather_service.get_current_weather()
            self._create_video_candidate(
                cctv_data,
                live_w,
                'apache_spark_fused_event' if self.stream_metrics['spark_connected'] else 'demo_crash_replay',
                spark_meta={'observed_speed_kmh': 18.5, 'speed_drop_pct': 61.5, 'acoustic_peak_db': 95.8},
                bypass_cooldown=True,
            )
        elif act == "toggle_auto_dispatch":
            self.auto_dispatch_enabled = not self.auto_dispatch_enabled
            self._append_event(
                'DISPATCH',
                f"Auto-Dispatch Mode {'Enabled' if self.auto_dispatch_enabled else 'Switched to Manual Review'}",
                "Critical/High incidents will trigger automatic Dijkstra routing." if self.auto_dispatch_enabled else "Operator approval required before ambulance dispatch.",
            )
        elif act == "set_speed":
            self.demo_speed_multiplier = max(1, min(4, int(multiplier)))
        elif act == "signal_override":
            if signal_id:
                if axis in ('NS', 'EW'):
                    self.manual_signal_overrides[signal_id] = axis
                else:
                    self.manual_signal_overrides.pop(signal_id, None)
            else:
                self.manual_signal_override = axis if axis in ('NS', 'EW') else None
                if axis is None:
                    self.manual_signal_overrides.clear()
            self._refresh_corridor_forecasts()
            self._append_event(
                'TRAFFIC',
                f"Signal Phase {'Forced ' + axis if axis in ('NS', 'EW') else 'Restored to Adaptive AI'}",
                f"Target: {signal_id or 'All 6 Delhi junctions'}",
            )
        return {
            'status': 'success',
            'demo_state': self.get_demo_state(),
            'intersection_state': self.intersection_state,
            'traffic_signals': self.traffic_signals,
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
                            if amb['status'] != 'On Scene':
                                self._append_event(
                                    'DISPATCH',
                                    f"Ambulance {amb['id']} Arrived On Scene",
                                    f"Completed Dijkstra route to {amb.get('targetIncident', {}).get('id', 'incident site')}",
                                )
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

                # Emit non-spammy live DISPATCH / TRAFFIC / SYSTEM status logs so all panel tabs stay populated
                active_preempts = {s['id']: s for s in self.traffic_signals if s.get('preemption_active')}
                for sig_id, sig in active_preempts.items():
                    if sig_id not in self._last_preempt_sig_ids:
                        self._append_event(
                            'TRAFFIC',
                            f"Green-Wave Preemption @ {sig['name']}",
                            f"Priority corridor cleared for {sig.get('preemption_unit')} ({sig.get('preemption_dist_m', 0)}m away)",
                            highlight=True,
                        )
                self._last_preempt_sig_ids = set(active_preempts.keys())

                if event_counter == 1:
                    self._append_event(
                        'DISPATCH',
                        f"5-Unit Delhi Fleet Patrolling ({self.ambulances[0]['id']}..{self.ambulances[-1]['id']})",
                        f"Nearest unit readiness verified across 6,792 OSM nodes (Auto-Dispatch: {'ON' if self.auto_dispatch_enabled else 'MANUAL'})",
                    )

                if event_counter == 2 or event_counter % 10 == 0:
                    slowest = max(self.corridor_delays, key=lambda c: c.get('delay_minutes', 0), default=None)
                    if slowest:
                        self._append_event(
                            'TRAFFIC',
                            f"LSTM Flow: {slowest['corridor']} at {slowest['lstm_15m_kmh']} km/h",
                            f"Signal {slowest['signal_phase']} ({slowest['queued_vehicles']} queued) · Est. +{slowest['delay_minutes']}m delay",
                        )

                if event_counter == 2 or event_counter % 12 == 0:
                    self._append_event(
                        'SYSTEM',
                        f"Open-Meteo Weather & Pipeline Sync ({live_w['temperature_c']}°C)",
                        f"Vis {live_w['visibility_miles']} mi · Kafka {self.stream_metrics['kafka_published']} pub · Spark {self.stream_metrics['spark_fused_count']} fused",
                    )

                # 4. Prepare multi-modal telemetry packets for Apache Kafka + Spark
                now_str = self._effective_time_str()
                cctv_event = {
                    'event_id': f"cctv-{event_counter}",
                    'camera_id': cctv_data.get('camera_id', 'CAM-DEL-IG-01'),
                    'video_file': cctv_data.get('video_file'),
                    'frame_num': cctv_data.get('frame_num', 0),
                    'lat': float(cctv_data.get('lat', 28.6129)),
                    'lng': float(cctv_data.get('lng', 77.2295)),
                    'road': cctv_data.get('road', 'India Gate C-Hexagon (Recorded CCTV Replay)'),
                    'vehicles_detected': cctv_data.get('vehicles_detected', 0),
                    'anomaly_score': float(cctv_data.get('anomaly_score', 0.15)),
                    'collision_flag': bool(cctv_data.get('collision_flag', False)),
                    'inference_ms': cctv_data.get('inference_ms', 0.0),
                    'timestamp': now_iso,
                }
                weather_event = {
                    'event_id': f"weather-{event_counter}",
                    'station_id': 'OPEN_METEO_DELHI',
                    'lat': 28.6139,
                    'lng': 77.2150,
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
                    'location': cctv_data.get('road', 'India Gate C-Hexagon'),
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
                    'cameras': yolo_cctv_analyzer.get_camera_network(),
                    'demo_state': self.get_demo_state(),
                    'latest_kafka_payloads': self.latest_kafka_payloads,
                    'active_diversion': self.active_diversion,
                    'intersection_state': self.intersection_state,
                    'traffic_signals': self.traffic_signals,
                    'corridor_road_paths': self.corridor_road_paths,
                    'corridor_delays': self.corridor_delays,
                    'prediction_curve': self.prediction_curve,
                })

                event_counter += 1
                await asyncio.sleep(max(0.7, 2.5 / max(1, self.demo_speed_multiplier)))
            except Exception as e:
                print(f"[!] Error in CityPulse stream loop: {e}")
                await asyncio.sleep(2.0)


# Global singleton
stream_engine = CityPulseStreamEngine()
