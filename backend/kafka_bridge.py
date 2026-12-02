"""Real Apache Kafka producer and consumer bridge for CityPulse.

When KAFKA_ENABLED=true and a broker is reachable at KAFKA_BOOTSTRAP_SERVERS,
the backend publishes telemetry across all 6 pipeline topics and consumes real
records back with actual Kafka partition, offset, and timestamp metadata.
"""

import asyncio
import json
import os
import time
from typing import Awaitable, Callable, Dict, Any

TOPICS = [
    "cctv-events",
    "gps-events",
    "weather-events",
    "sensor-events",
    "audio-events",
    "fused-events",
]


class KafkaBridge:
    def __init__(self) -> None:
        self.enabled = os.getenv("KAFKA_ENABLED", "false").lower() == "true"
        self.bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
        self.connected = False
        self._producer = None
        self._consumer = None
        self._running = False
        self.messages_published = 0
        self.messages_consumed = 0
        self.last_error: str | None = None
        self.topic_offsets: Dict[str, Dict[str, Any]] = {}

    def _ensure_topics(self) -> None:
        """Create pipeline topics in KRaft Kafka if missing so Spark/Consumer never wait on unknown topics."""
        try:
            from kafka.admin import KafkaAdminClient, NewTopic
            admin = KafkaAdminClient(bootstrap_servers=[self.bootstrap_servers], request_timeout_ms=5000)
            existing = set(admin.list_topics())
            missing = [NewTopic(name=t, num_partitions=1, replication_factor=1) for t in TOPICS if t not in existing]
            if missing:
                admin.create_topics(new_topics=missing, validate_only=False)
                print(f"[+] Created missing Kafka topics: {[t.name for t in missing]}")
            admin.close()
        except Exception as exc:
            # auto.create.topics.enable handles creation on produce if admin skips
            print(f"[*] Kafka topic pre-creation check note: {exc}")

    def publish(self, topic: str, key: str, payload: dict) -> bool:
        """Publish one JSON event to Kafka. Returns False when broker mode is off/unreachable."""
        if not self.enabled:
            return False
        try:
            from kafka import KafkaProducer
            if self._producer is None:
                self._ensure_topics()
                self._producer = KafkaProducer(
                    bootstrap_servers=[self.bootstrap_servers],
                    value_serializer=lambda value: json.dumps(value).encode("utf-8"),
                    key_serializer=lambda value: value.encode("utf-8"),
                    request_timeout_ms=5000,
                )
            fut = self._producer.send(topic, key=key, value=payload)
            rec_meta = fut.get(timeout=5)
            self.messages_published += 1
            self.topic_offsets[topic] = {
                "partition": rec_meta.partition,
                "offset": rec_meta.offset,
            }
            self.connected = True
            self.last_error = None
            return True
        except Exception as exc:
            self.connected = False
            self.last_error = str(exc)
            print(f"[!] Kafka publish unavailable ({topic}): {exc}")
            if self._producer:
                try:
                    self._producer.close(timeout=1)
                except Exception:
                    pass
                self._producer = None
            return False

    async def consume(
        self,
        handler: Callable[[str, dict, dict], Awaitable[None]],
    ) -> None:
        """Read real Kafka records and forward payload + broker metadata to the app."""
        if not self.enabled:
            return
        loop = asyncio.get_running_loop()
        self._running = True
        await asyncio.to_thread(self._consume_forever, loop, handler)

    def _consume_forever(self, loop, handler) -> None:
        while self._running:
            try:
                from kafka import KafkaConsumer
                self._ensure_topics()
                self._consumer = KafkaConsumer(
                    *TOPICS,
                    bootstrap_servers=[self.bootstrap_servers],
                    group_id=os.getenv("KAFKA_GROUP_ID", "citypulse-backend-v2"),
                    auto_offset_reset="latest",
                    enable_auto_commit=True,
                    value_deserializer=lambda raw: json.loads(raw.decode("utf-8")),
                    consumer_timeout_ms=1000,
                )
                self.connected = True
                self.last_error = None
                print(f"[+] Kafka consumer connected to {self.bootstrap_servers} subscribed to {TOPICS}")
                while self._running:
                    for record in self._consumer:
                        if not self._running:
                            break
                        self.messages_consumed += 1
                        prev = self.topic_offsets.get(record.topic)
                        if not prev or record.offset >= prev.get("offset", -1):
                            self.topic_offsets[record.topic] = {
                                "partition": record.partition,
                                "offset": record.offset,
                            }
                        metadata = {
                            "transport": "apache_kafka",
                            "kafka_connected": True,
                            "partition": record.partition,
                            "offset": record.offset,
                            "broker_timestamp_ms": record.timestamp,
                        }
                        asyncio.run_coroutine_threadsafe(
                            handler(record.topic, record.value, metadata), loop
                        )
            except Exception as exc:
                self.connected = False
                self.last_error = str(exc)
                print(f"[!] Kafka consumer reconnect in 3s: {exc}")
                time.sleep(3)
            finally:
                if self._consumer:
                    try:
                        self._consumer.close()
                    except Exception:
                        pass
                    self._consumer = None

    def stop(self) -> None:
        self._running = False
        if self._producer:
            try:
                self._producer.close(timeout=2)
            except Exception:
                pass
            self._producer = None
        if self._consumer:
            try:
                self._consumer.close()
            except Exception:
                pass
            self._consumer = None


kafka_bridge = KafkaBridge()
