"""
Real-Time Stream Engine & State Store
Ingests multi-modal sensor telemetry, runs live inference via the 4 ML models,
updates ambulance kinematics along Dijkstra routes, and broadcasts live state via WebSockets.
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

# Initial ambulance fleet deployed across key Delhi corridors
DEFAULT_AMBULANCES = [
    {'id': 'AMB-01', 'lat': 28.6250, 'lng': 77.2050, 'currentRoad': 'Connaught Outer Circle', 'status': 'Patrolling', 'targetIncident': None, 'eta': '5.0 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-02', 'lat': 28.5890, 'lng': 77.2210, 'currentRoad': 'Lodhi Road', 'status': 'Patrolling', 'targetIncident': None, 'eta': '4.2 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-03', 'lat': 28.6380, 'lng': 77.2280, 'currentRoad': 'Barakhamba Road', 'status': 'Patrolling', 'targetIncident': None, 'eta': '3.8 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-04', 'lat': 28.6010, 'lng': 77.1950, 'currentRoad': 'Ring Road South', 'status': 'Patrolling', 'targetIncident': None, 'eta': '6.1 mins', 'route_coords': [], 'route_idx': 0},
    {'id': 'AMB-05', 'lat': 28.6490, 'lng': 77.1820, 'currentRoad': 'Pusa Road', 'status': 'Patrolling', 'targetIncident': None, 'eta': '5.5 mins', 'route_coords': [], 'route_idx': 0}
]

class CityPulseStreamEngine:
    def __init__(self):
        self.ambulances = list(DEFAULT_AMBULANCES)
        self.incidents = []
        self.events_log = []
        self.stream_metrics = {
            'cctv_fps': 0.0,
            'ambulances_active': 5,
            'weather_temp_c': None,
            'events_processed': 0,
            'ml_latency_ms': 0.0,
            'active_incidents': 0,
            'stream_mode': 'local_recorded_video_replay',
            'kafka_connected': False,
            'spark_connected': False,
            'last_event_source': None
        }
        self.latest_kafka_payloads = {}
        self._broker_metadata = {}
        self.is_running = False
        self._last_camera_incident_at = 0.0
        self._next_video_incident_id = 102

    def _create_video_candidate(self, cctv_data: dict, live_w: dict, source: str) -> bool:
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
        pred_speed = ml_engine.forecast_speed([35.0] * 5)
        now_str = datetime.now().strftime("%H:%M:%S")
        incident = {
            'id': f"INC-CCTV-{self._next_video_incident_id:04d}",
            'type': 'Possible Road Incident',
            'severity': xgb_result['severity_level'],
            'severity_label': xgb_result['severity_label'],
            'lat': float(cctv_data.get('lat', 28.5720)),
            'lng': float(cctv_data.get('lng', 77.2120)),
            'road': cctv_data.get('road', 'Recorded CCTV replay location (demo coordinate)'),
            'description': (
                f"{source}: YOLO vehicle-overlap heuristic flagged frame "
                f"{cctv_data.get('frame_num', 'unknown')} in {cctv_data.get('video_file', 'camera stream')}. "
                "Manual review required."
            ),
            'timestamp': now_str, 'status': 'Candidate', 'source': source,
            'ml_metadata': {
                'rf_confidence': round(rf_result['incident_probability'] * 100, 1),
                'xgb_severity': xgb_result['severity_label'],
                'predicted_speed_15m': pred_speed,
                'forecast_data_source': 'synthetic_speed_sequences',
                'camera_anomaly_score': cctv_data['anomaly_score'],
                'manual_review_required': True,
            },
        }
        self._next_video_incident_id += 1
        self._last_camera_incident_at = time.monotonic()
        self.incidents.insert(0, incident)
        self.incidents = self.incidents[:15]
        save_incident(incident)
        self.events_log.insert(0, {
            'id': f"EVT-{len(self.events_log)+1:03d}", 'time': now_str,
            'type': 'CCTV_REPLAY', 'title': f"Video Candidate ({xgb_result['severity_label']})",
            'desc': f"{cctv_data.get('video_file', 'camera stream')} | review required",
            'highlight': True, 'source': source,
        })
        self.events_log = self.events_log[:50]
        self.stream_metrics['last_event_source'] = source
        return True

    async def ingest_kafka_event(self, topic: str, payload: dict, metadata: dict) -> None:
        """Receive a real broker record and make its broker metadata visible to the API/UI."""
        self.stream_metrics['kafka_connected'] = True
        self._broker_metadata[topic] = metadata
        self.latest_kafka_payloads[topic] = {"topic": topic, **metadata, **payload}
        if topic == 'cctv-events' and os.getenv("SPARK_ENABLED", "false").lower() != "true":
            live_w = weather_service.get_current_weather()
            self._create_video_candidate(payload, live_w, 'apache_kafka_recorded_video_replay')
        elif topic == 'fused-events':
            # Spark has already joined the camera reading with its nearby weather/audio data.
            fused_camera = {
                'collision_flag': payload.get('cctv_collision', False),
                'anomaly_score': payload.get('cctv_anomaly', 0.0),
                'camera_id': payload.get('camera_id'),
                'video_file': 'Kafka/Spark fused camera event',
                'frame_num': payload.get('event_time'),
                'lat': payload.get('lat', 28.5720),
                'lng': payload.get('lng', 77.2120),
                'road': 'Kafka/Spark fused replay location',
            }
            weather = {
                'temperature_f': payload.get('temperature_f', 75.0),
                'humidity_pct': payload.get('humidity_pct', 70.0),
                'visibility_miles': payload.get('visibility_mi', 3.0),
                'wind_speed_mph': payload.get('wind_speed_mph', 5.0),
                'precipitation_in': payload.get('precipitation_in', 0.0),
            }
            self.stream_metrics['spark_connected'] = True
            self._create_video_candidate(fused_camera, weather, 'apache_spark_fused_event')

    def dispatch_ambulance(self, ambulance_id: str, incident_id: str, dest_lat: float, dest_lng: float) -> dict:
        """
        Dispatches specified ambulance along a real Dijkstra path.
        """
        amb = next((a for a in self.ambulances if a['id'] == ambulance_id), None)
        if not amb:
            # Pick closest
            amb = self.ambulances[0]

        # Calculate Dijkstra route with real-time weather rain friction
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
            rain_friction_factor=rain_factor
        )

        amb['status'] = 'Dispatched'
        amb['targetIncident'] = {'lat': dest_lat, 'lng': dest_lng, 'id': incident_id}
        amb['eta'] = f"{route_data['eta_minutes']} mins"
        amb['route_coords'] = route_data['polyline']
        amb['route_idx'] = 0

        event = {
            'id': f"EVT-{len(self.events_log)+1:03d}",
            'time': datetime.now().strftime("%H:%M:%S"),
            'type': 'DISPATCH',
            'title': f"Ambulance {amb['id']} Dispatched via Dijkstra Route",
            'desc': f"ETA: {route_data['eta_minutes']}m | Distance: {route_data['distance_meters']}m ({route_data['nodes_traversed']} nodes)",
            'highlight': True
        }
        self.events_log.insert(0, event)
        self.events_log = self.events_log[:50]

        # Persist dispatch record to SQLite
        save_dispatch({
            'ambulance_id': amb['id'],
            'incident_id': incident_id,
            'dest_lat': dest_lat,
            'dest_lng': dest_lng,
            'eta_minutes': route_data['eta_minutes'],
            'distance_meters': route_data['distance_meters'],
            'status': 'Dispatched'
        })

        return {
            'ambulance_id': amb['id'],
            'route': route_data['polyline'],
            'eta_seconds': route_data['eta_seconds'],
            'eta_minutes': route_data['eta_minutes'],
            'distance_meters': route_data['distance_meters']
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
                rain_friction_factor=rain_factor
            )
            options.append((route['eta_seconds'], ambulance, route))
        _, selected, route = min(options, key=lambda item: item[0])
        return {'ambulance': selected, 'route': route}

    def inject_citizen_report(self, text: str, road: str = None, lat: float = None, lng: float = None, auto_dispatch: bool = True) -> dict:
        """
        Processes an ad-hoc citizen emergency report using real ML Model 4 (TF-IDF NLP)
        combined with current atmospheric readings from Model 1 & 2.
        Saves to SQLite, raises an immediate priority alert, and optionally dispatches the nearest ambulance.
        """
        now_str = datetime.now().strftime("%H:%M:%S")
        live_w = weather_service.get_current_weather()
        
        # 1. Real NLP Model 4 inference on citizen text
        nlp_res = ml_engine.classify_text(text)
        is_emergency = nlp_res.get('is_emergency', True)
        nlp_confidence = round(nlp_res.get('confidence', 0.88) * 100, 1)

        # 2. Weather & Context feature preparation for Model 1 (RF) & Model 2 (XGBoost)
        features = {
            'Temperature(F)': live_w.get('temperature_f', 75.0),
            'Humidity(%)': live_w.get('humidity_pct', 80.0),
            'Visibility(mi)': live_w.get('visibility_miles', 3.0),
            'Wind_Speed(mph)': live_w.get('wind_speed_mph', 8.0),
            'Precipitation(in)': live_w.get('precipitation_in', 0.0),
            'Traffic_Signal': 1,
            'Junction': 1,
            'Crossing': 1,
            'Is_Day': 1 if 6 <= datetime.now().hour <= 18 else 0,
            'Hour': datetime.now().hour,
            'DayOfWeek': datetime.now().weekday(),
            'Month': datetime.now().month
        }
        rf_res = ml_engine.predict_incident(features)
        xgb_res = ml_engine.predict_severity(features)

        # Elevate severity if NLP detects emergency or high urgency keywords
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

        # 3. Forecast local speed drop using Model 3 (PyTorch LSTM)
        hist_speeds = [38.0, 30.0, 22.0, 15.0, 8.0] if severity_level >= 3 else [42.0, 36.0, 31.0, 25.0, 20.0]
        lstm_speed = ml_engine.forecast_speed(hist_speeds)

        # Default coordinates (Central Delhi landmarks)
        default_locations = [
            {'name': 'Connaught Place Radial 1', 'lat': 28.6315, 'lng': 77.2167},
            {'name': 'AIIMS Trauma Centre Approach', 'lat': 28.5672, 'lng': 77.2100},
            {'name': 'India Gate Roundabout', 'lat': 28.6129, 'lng': 77.2295},
            {'name': 'Dhaula Kuan Flyover', 'lat': 28.5916, 'lng': 77.1615},
            {'name': 'Ring Road - Moolchand', 'lat': 28.5670, 'lng': 77.2340}
        ]
        target_loc = random.choice(default_locations)
        final_lat = round(float(lat) if lat is not None else target_loc['lat'], 5)
        final_lng = round(float(lng) if lng is not None else target_loc['lng'], 5)
        final_road = road if road else target_loc['name']

        # Construct incident record
        inc_id = f"INC-SOS-{int(time.time()) % 10000:04d}"
        new_inc = {
            'id': inc_id,
            'type': 'Citizen SOS Emergency',
            'severity': severity_level,
            'severity_label': severity_label,
            'lat': final_lat,
            'lng': final_lng,
            'road': final_road,
            'description': f"SOS Bystander: \"{text[:75]}\" | NLP Urgency: {nlp_confidence}%",
            'timestamp': now_str,
            'status': 'Active',
            'ml_metadata': {
                'rf_confidence': round(rf_res['confidence'] * 100, 1),
                'xgb_severity': severity_label,
                'predicted_speed_15m': lstm_speed,
                'nlp_emergency_flag': is_emergency,
                'nlp_confidence': nlp_confidence,
                'nlp_raw_text': text
            }
        }

        # Persist and prioritize
        save_incident(new_inc)
        self.incidents.insert(0, new_inc)
        self.stream_metrics['active_incidents'] = len([i for i in self.incidents if i['status'] == 'Active'])

        event = {
            'id': f"EVT-{len(self.events_log)+1:03d}",
            'time': now_str,
            'type': 'CITIZEN_SOS',
            'title': f"EMERGENCY SOS INJECTED: {severity_label.upper()}",
            'desc': f"{final_road} - \"{text[:50]}...\" (NLP Score: {nlp_confidence}%)",
            'highlight': True
        }
        self.events_log.insert(0, event)
        self.events_log = self.events_log[:50]

        dispatch_result = None
        if auto_dispatch:
            # Select by calculated road travel time, not straight-line distance.
            selection = self.select_best_ambulance(final_lat, final_lng, lstm_speed)
            dispatch_result = self.dispatch_ambulance(
                ambulance_id=selection['ambulance']['id'],
                incident_id=inc_id,
                dest_lat=final_lat,
                dest_lng=final_lng
            )

        return {
            'status': 'success',
            'incident': new_inc,
            'dispatch': dispatch_result
        }

    async def start(self):
        """
        Continuous stream loop: runs real ML inferences on incoming telemetry batches
        and pushes updates over WebSockets.
        """
        self.is_running = True
        print("[*] CityPulse Stream Engine started.")

        incident_id_counter = 102
        event_counter = 1

        while self.is_running:
            try:
                start_t = time.perf_counter()
                now_str = datetime.now().strftime("%H:%M:%S")

                # 1. Update ambulance positions along route (kinematics)
                cctv_data = yolo_cctv_analyzer.process_next_frame()
                for amb in self.ambulances:
                    if amb['status'] == 'Dispatched' and amb.get('route_coords'):
                        route = amb['route_coords']
                        curr_idx = amb.get('route_idx', 0)
                        if curr_idx < len(route) - 1:
                            # Advance along polyline
                            amb['route_idx'] += 1
                            next_pt = route[amb['route_idx']]
                            amb['lat'] = next_pt[0]
                            amb['lng'] = next_pt[1]
                            rem_pts = len(route) - amb['route_idx']
                            amb['eta'] = f"{max(0.5, round(rem_pts * 0.8, 1))} min"
                        else:
                            amb['status'] = 'On Scene'
                            amb['eta'] = 'On Scene'
                    elif amb['status'] == 'Patrolling':
                        # Subtle realistic patrol wander
                        amb['lat'] += (random.random() - 0.5) * 0.0004
                        amb['lng'] += (random.random() - 0.5) * 0.0004

                # 2. Create a candidate only from the recorded-video observation.
                # Weather is real when available; road/GPS/audio streams are not invented here.
                live_w = weather_service.get_current_weather()
                self.stream_metrics['weather_temp_c'] = live_w['temperature_c']
                self.stream_metrics['cctv_fps'] = cctv_data.get('fps', 0.0)

                # When Kafka is enabled, publish the actual replay observation and
                # weather snapshot. The broker consumer creates the candidate after
                # reading the record back, so the decision path is genuinely brokered.
                cctv_event = {
                    **cctv_data,
                    'event_id': f"cctv-replay-{event_counter}",
                    'camera_id': 'CAM-DEMO-001',
                    'lat': 28.5720,
                    'lng': 77.2120,
                    'road': 'Recorded CCTV replay location (demo coordinate)',
                    'timestamp': datetime.now().isoformat(),
                }
                weather_event = {
                    'event_id': f"weather-live-{event_counter}",
                    # Weather is city-wide, but use the camera location in this demo
                    # so Spark's spatial join can associate the two observations.
                    'station_id': 'OPEN_METEO_DELHI', 'lat': 28.5720, 'lng': 77.2120,
                    'timestamp': datetime.now().isoformat(),
                    'temperature_f': live_w['temperature_f'], 'humidity_pct': live_w['humidity_pct'],
                    'visibility_mi': live_w['visibility_miles'], 'wind_speed_mph': live_w['wind_speed_mph'],
                    'precipitation_in': live_w['precipitation_in'],
                }
                broker_published = kafka_bridge.publish('cctv-events', cctv_event['event_id'], cctv_event)
                if broker_published:
                    kafka_bridge.publish('weather-events', weather_event['event_id'], weather_event)
                    self.stream_metrics['kafka_connected'] = kafka_bridge.connected

                cooldown_elapsed = time.monotonic() - self._last_camera_incident_at
                if (not broker_published) and cctv_data.get('collision_flag') and cooldown_elapsed >= 20:
                    features = {
                        'Temperature(F)': live_w['temperature_f'],
                        'Humidity(%)': live_w['humidity_pct'],
                        'Visibility(mi)': live_w['visibility_miles'],
                        'Wind_Speed(mph)': live_w['wind_speed_mph'],
                        'Precipitation(in)': live_w['precipitation_in'],
                        # These road-context fields are unknown for a replayed camera frame.
                        # Zero means "not observed" and is recorded as a limitation in the event.
                        'Traffic_Signal': 0,
                        'Junction': 0,
                        'Crossing': 0,
                        'Is_Day': 1 if 6 <= datetime.now().hour <= 18 else 0,
                        'Hour': datetime.now().hour,
                        'DayOfWeek': datetime.now().weekday(),
                        'Month': datetime.now().month
                    }

                    # The saved Random Forest predicts high severity, not incident/no-incident.
                    rf_result = ml_engine.predict_incident(features)
                    xgb_result = ml_engine.predict_severity(features)
                    # The LSTM still uses synthetic traffic training data. Keep this value visible
                    # as a forecast experiment, not as measured Delhi sensor speed.
                    pred_speed = ml_engine.forecast_speed([35.0, 35.0, 35.0, 35.0, 35.0])
                    camera_location = {
                        'lat': 28.5720,
                        'lng': 77.2120,
                        'road': 'Recorded CCTV replay location (demo coordinate)'
                    }
                    new_inc = {
                        'id': f"INC-CCTV-{incident_id_counter:04d}",
                        'type': 'Possible Road Incident',
                        'severity': xgb_result['severity_level'],
                        'severity_label': xgb_result['severity_label'],
                        'lat': camera_location['lat'],
                        'lng': camera_location['lng'],
                        'road': camera_location['road'],
                        'description': (
                            f"Recorded-video replay: YOLO vehicle-overlap heuristic flagged frame "
                            f"{cctv_data['frame_num']} in {cctv_data['video_file']}. Manual review required."
                        ),
                        'timestamp': now_str,
                        'status': 'Candidate',
                        'source': 'recorded_video_replay',
                        'ml_metadata': {
                            'rf_confidence': round(rf_result['incident_probability'] * 100, 1),
                            'xgb_severity': xgb_result['severity_label'],
                            'predicted_speed_15m': pred_speed,
                            'forecast_data_source': 'synthetic_speed_sequences',
                            'camera_anomaly_score': cctv_data['anomaly_score'],
                            'manual_review_required': True
                        }
                    }
                    incident_id_counter += 1
                    self._last_camera_incident_at = time.monotonic()
                    self.incidents.insert(0, new_inc)
                    self.incidents = self.incidents[:15]
                    save_incident(new_inc)
                    self.events_log.insert(0, {
                        'id': f"EVT-{len(self.events_log)+1:03d}",
                        'time': now_str,
                        'type': 'CCTV_REPLAY',
                        'title': f"Video Candidate ({xgb_result['severity_label']})",
                        'desc': f"{cctv_data['video_file']} frame {cctv_data['frame_num']} | review required",
                        'highlight': True,
                        'source': 'recorded_video_replay'
                    })
                    self.events_log = self.events_log[:50]
                    self.stream_metrics['last_event_source'] = 'recorded_video_replay'

                # Update live metrics
                elapsed = (time.perf_counter() - start_t) * 1000
                self.stream_metrics['events_processed'] += 1
                self.stream_metrics['ml_latency_ms'] = round(elapsed, 1)
                self.stream_metrics['active_incidents'] = len(self.incidents)

                # Expose source observations for the inspector. These are local replay
                # observations, not Kafka records, until a broker consumer is connected.
                self.latest_kafka_payloads = {
                    'cctv-events': {
                        'topic': 'cctv-events',
                        'transport': 'local_direct_replay',
                        'kafka_connected': False,
                        'partition': None,
                        'offset': None,
                        'timestamp': datetime.now().isoformat(),
                        'source_video': cctv_data['video_file'],
                        'frame_number': cctv_data['frame_num'],
                        'yolo_detected_vehicles': cctv_data['vehicles_detected'],
                        'anomaly_score': cctv_data['anomaly_score'],
                        'collision_flag': cctv_data['collision_flag'],
                        'inference_ms': cctv_data.get('inference_ms'),
                        'frame_preview': '/cctv_live_frame.jpg'
                    },
                    'gps-events': {
                        'topic': 'gps-events',
                        'transport': 'simulated_fleet_state',
                        'kafka_connected': False,
                        'partition': None,
                        'offset': None,
                        'timestamp': datetime.now().isoformat(),
                        'fleet_size': len(self.ambulances),
                        'dispatched_units': sum(1 for a in self.ambulances if a['status'] == 'Dispatched')
                    },
                    'weather-events': {
                        'topic': 'weather-events',
                        'transport': 'direct_open_meteo_request',
                        'kafka_connected': False,
                        'partition': None,
                        'offset': None,
                        'timestamp': datetime.now().isoformat(),
                        'station': 'VIDD New Delhi (Open-Meteo Live)',
                        'temp_c': live_w['temperature_c'],
                        'temp_f': live_w['temperature_f'],
                        'humidity_pct': live_w['humidity_pct'],
                        'rain_mm': live_w['rain_mm'],
                        'wind_mph': live_w['wind_speed_mph'],
                        'description': live_w['description']
                    },
                    'sensor-events': {
                        'topic': 'sensor-events',
                        'transport': 'not_connected',
                        'kafka_connected': False,
                        'partition': None,
                        'offset': None,
                        'timestamp': datetime.now().isoformat(),
                        'status': 'No live road-sensor source is connected.'
                    }
                }
                # Preserve real Kafka partition/offset metadata when broker mode is on.
                for topic, metadata in self._broker_metadata.items():
                    if topic in self.latest_kafka_payloads:
                        self.latest_kafka_payloads[topic].update(metadata)

                # 3. Broadcast real-time snapshot over WebSocket
                payload = {
                    'type': 'TELEMETRY_SNAPSHOT',
                    'timestamp': now_str,
                    'ambulances': self.ambulances,
                    'incidents': self.incidents,
                    'events': self.events_log,
                    'metrics': self.stream_metrics
                }
                await ws_manager.broadcast(payload)

                event_counter += 1
                await asyncio.sleep(2.5)

            except Exception as e:
                print(f"[!] Error in CityPulse stream loop: {e}")
                await asyncio.sleep(2.0)

# Global singleton
stream_engine = CityPulseStreamEngine()
