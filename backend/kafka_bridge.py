"""Optional real Apache Kafka producer and consumer for CityPulse.

The app remains usable without a broker. Set KAFKA_ENABLED=true only after the
broker in kafka/docker-compose.yml is running. In that mode the bridge exposes
actual topic, partition, and offset metadata instead of fabricated values.
"""

import asyncio
import json
import os
from typing import Awaitable, Callable

TOPICS = ["cctv-events", "weather-events", "fused-events"]


class KafkaBridge:
    def __init__(self) -> None:
        self.enabled = os.getenv("KAFKA_ENABLED", "false").lower() == "true"
        self.bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
        self.connected = False
        self._producer = None
        self._consumer = None
        self._running = False

    def publish(self, topic: str, key: str, payload: dict) -> bool:
        """Publish one validated JSON event. Returns False when broker mode is off."""
        if not self.enabled:
            return False
        try:
            from kafka import KafkaProducer
            if self._producer is None:
                self._producer = KafkaProducer(
                    bootstrap_servers=[self.bootstrap_servers],
                    value_serializer=lambda value: json.dumps(value).encode("utf-8"),
                    key_serializer=lambda value: value.encode("utf-8"),
                    request_timeout_ms=5000,
                )
            self._producer.send(topic, key=key, value=payload)
            self._producer.flush(timeout=5)
            self.connected = True
            return True
        except Exception as exc:
            self.connected = False
            print(f"[!] Kafka publish unavailable: {exc}")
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
        try:
            from kafka import KafkaConsumer
            self._consumer = KafkaConsumer(
                *TOPICS,
                bootstrap_servers=[self.bootstrap_servers],
                group_id=os.getenv("KAFKA_GROUP_ID", "citypulse-backend-v1"),
                auto_offset_reset="latest",
                enable_auto_commit=True,
                value_deserializer=lambda raw: json.loads(raw.decode("utf-8")),
                consumer_timeout_ms=1000,
            )
            self.connected = True
            print(f"[+] Kafka consumer connected to {self.bootstrap_servers}")
            while self._running:
                for record in self._consumer:
                    metadata = {
                        "transport": "apache_kafka",
                        "kafka_connected": True,
                        "partition": record.partition,
                        "offset": record.offset,
                        "timestamp": record.timestamp,
                    }
                    asyncio.run_coroutine_threadsafe(
                        handler(record.topic, record.value, metadata), loop
                    )
        except Exception as exc:
            self.connected = False
            print(f"[!] Kafka consumer unavailable: {exc}")
        finally:
            if self._consumer:
                self._consumer.close()
            self._consumer = None

    def stop(self) -> None:
        self._running = False
        if self._producer:
            self._producer.close()
        if self._consumer:
            self._consumer.close()


kafka_bridge = KafkaBridge()
