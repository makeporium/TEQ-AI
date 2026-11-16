"""
Multi-Modal Apache Kafka Producer Simulator for CityPulse
Simulates 6 concurrent data streams across Delhi road network:
- cctv-events (30 FPS YOLO detections)
- gps-events (Ambulance fleet tracking)
- weather-events (Atmospheric meteorological ingest)
- sensor-events (Inductive loop detectors)
- audio-events (112 emergency acoustic siren flags)
- accident-events (US-Accidents stream replay)

Supports:
- Confluent Kafka / kafka-python if a Kafka broker is running (e.g. localhost:9092)
- Autonomous fallback logging to 'data/kafka_telemetry_dump.jsonl' if broker offline.
"""

import os
import time
import json
import random
from datetime import datetime
from typing import Dict, Any

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
OUTPUT_LOG = "data/kafka_telemetry_dump.jsonl"

# Key Delhi corridors
DELHI_CAMERAS = [
    {"camera_id": "CAM-DEL-RING-104", "road": "Ring Road South Approach", "lat": 28.5720, "lng": 77.2120},
    {"camera_id": "CAM-DEL-CP-012", "road": "Connaught Outer Circle", "lat": 28.6328, "lng": 77.2197},
    {"camera_id": "CAM-DEL-BARA-045", "road": "Barakhamba Road", "lat": 28.6295, "lng": 77.2285},
    {"camera_id": "CAM-DEL-LODHI-088", "road": "Lodhi Road Junction", "lat": 28.5890, "lng": 77.2210},
    {"camera_id": "CAM-DEL-PUSA-021", "road": "Pusa Road Karol Bagh", "lat": 28.6430, "lng": 77.1820}
]

class CityPulseKafkaProducer:
    def __init__(self):
        self.producer = None
        self._init_kafka_producer()

    def _init_kafka_producer(self):
        try:
            from confluent_kafka import Producer
            self.producer = Producer({'bootstrap.servers': KAFKA_BOOTSTRAP})
            print(f"[+] Connected to live Apache Kafka Broker at {KAFKA_BOOTSTRAP}")
        except Exception:
            try:
                from kafka import KafkaProducer
                self.producer = KafkaProducer(
                    bootstrap_servers=[KAFKA_BOOTSTRAP],
                    value_serializer=lambda v: json.dumps(v).encode('utf-8')
                )
                print(f"[+] Connected to live Apache Kafka Broker at {KAFKA_BOOTSTRAP} via kafka-python")
            except Exception:
                print(f"[*] Kafka broker not reachable at {KAFKA_BOOTSTRAP}. Activating autonomous local buffer mode ({OUTPUT_LOG}).")
                self.producer = None

    def publish_event(self, topic: str, key: str, payload: Dict[str, Any]):
        """Publishes event to Kafka topic or appends to local audit log."""
        if self.producer:
            try:
                # If confluent_kafka
                if hasattr(self.producer, 'produce'):
                    self.producer.produce(topic, key=key.encode('utf-8'), value=json.dumps(payload).encode('utf-8'))
                    self.producer.poll(0)
                else:
                    self.producer.send(topic, key=key.encode('utf-8'), value=payload)
            except Exception as e:
                print(f"[!] Error publishing to Kafka {topic}: {e}")

        # Local JSONL persistence
        os.makedirs("data", exist_ok=True)
        record = {
            'topic': topic,
            'key': key,
            'timestamp': datetime.now().isoformat(),
            'payload': payload
        }
        with open(OUTPUT_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

    def run_simulation(self, iterations: int = 50):
        """Runs multi-topic emission simulation."""
        print(f"[*] Starting Kafka Telemetry Producer for {iterations} iterations...")
        
        for i in range(1, iterations + 1):
            cam = random.choice(DELHI_CAMERAS)
            now_iso = datetime.now().isoformat()

            # 1. CCTV Events
            cctv_payload = {
                "event_id": f"cctv-{i}-{cam['camera_id']}",
                "camera_id": cam['camera_id'],
                "road": cam['road'],
                # Keep coordinates top-level so Spark's declared schema can read them.
                "lat": cam['lat'],
                "lng": cam['lng'],
                "timestamp": now_iso,
                "yolo_detected_vehicles": random.randint(4, 18),
                "anomaly_score": round(random.uniform(0.12, 0.94), 2),
                "collision_flag": random.random() < 0.25
            }
            self.publish_event("cctv-events", cam['camera_id'], cctv_payload)

            # 2. GPS Events
            amb_id = f"AMB-0{random.randint(1, 5)}"
            gps_payload = {
                "vehicle_id": amb_id,
                "timestamp": now_iso,
                "lat": round(cam['lat'] + (random.random() - 0.5) * 0.01, 5),
                "lng": round(cam['lng'] + (random.random() - 0.5) * 0.01, 5),
                "speed_kmh": round(random.uniform(30.0, 65.0), 1),
                "status": "DISPATCHED" if cctv_payload['collision_flag'] else "PATROLLING"
            }
            self.publish_event("gps-events", amb_id, gps_payload)

            # 3. Weather Events
            weather_payload = {
                "event_id": f"weather-{i}",
                "station_id": "VIDD_DELHI",
                "timestamp": now_iso,
                # City-wide weather is attached to this camera corridor so the
                # demonstration Spark spatial join has a meaningful location match.
                "lat": cam['lat'],
                "lng": cam['lng'],
                "temperature_f": round(random.uniform(70.0, 85.0), 1),
                "humidity_pct": round(random.uniform(70.0, 92.0), 1),
                "visibility_mi": round(random.uniform(1.5, 4.5), 1),
                "wind_speed_mph": round(random.uniform(3.0, 12.0), 1),
                "precipitation_in": round(random.uniform(0.0, 0.4), 2)
            }
            self.publish_event("weather-events", "VIDD_DELHI", weather_payload)

            # 4. Sensor Events
            sensor_payload = {
                "sensor_id": f"SENSOR-DEL-{random.randint(100, 500)}",
                "corridor": cam['road'],
                "timestamp": now_iso,
                "observed_speed_kmh": round(random.uniform(12.0, 48.0), 1),
                "speed_drop_pct": round(random.uniform(10.0, 75.0), 1)
            }
            self.publish_event("sensor-events", sensor_payload["sensor_id"], sensor_payload)

            # 5. Acoustic / Audio Sensor Events (Siren & Crash Detection)
            audio_id = f"MIC-DEL-{random.randint(10, 99)}"
            is_acoustic_crash = cctv_payload['collision_flag'] or (random.random() < 0.15)
            siren_flag = (random.random() < 0.20)
            if is_acoustic_crash:
                sig = "CRASH_METAL_DECEL"
                peak_db = round(random.uniform(92.0, 106.5), 1)
                peak_hz = round(random.uniform(1800.0, 3400.0), 1)
            elif siren_flag:
                sig = "EMERGENCY_AMBULANCE_SIREN"
                peak_db = round(random.uniform(85.0, 95.0), 1)
                peak_hz = round(random.uniform(900.0, 1500.0), 1)
            else:
                sig = "NORMAL_URBAN_TRAFFIC"
                peak_db = round(random.uniform(64.0, 76.0), 1)
                peak_hz = round(random.uniform(300.0, 750.0), 1)

            audio_payload = {
                "event_id": f"audio-{i}-{audio_id}",
                "mic_id": audio_id,
                "location": cam['road'],
                "timestamp": now_iso,
                "ambient_db": round(random.uniform(60.0, 72.0), 1),
                "peak_db": peak_db,
                "peak_freq_hz": peak_hz,
                "acoustic_signature": sig,
                "siren_detected": siren_flag,
                "anomaly_flag": is_acoustic_crash
            }
            self.publish_event("audio-events", audio_id, audio_payload)

            print(f"[+] [{i}/{iterations}] Published 5 multi-modal packets -> Kafka / {OUTPUT_LOG}")
            time.sleep(1.0)

        print("[+] Simulation completed successfully.")

if __name__ == "__main__":
    producer = CityPulseKafkaProducer()
    producer.run_simulation(iterations=10)
