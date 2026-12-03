# CityPulse (TEQ AI) — Apache Kafka & PySpark Explained (Zero to Code)

> **Goal:** Even if you have never worked with Kafka or Spark before, this guide explains **what they are**, **why CityPulse uses them**, and **what every block of code does** in `backend/kafka_bridge.py`, `kafka/run_local_kafka.py`, and `spark/streaming_feature_join.py`.

---

## 1. Plain-English Analogy (Learn in 60 Seconds)

Imagine a busy **Delhi Traffic Control Room** with 5 different people shouting updates every 2.5 seconds:
1. **CCTV Guy** (`cctv-events`) — *"2 cars overlapped at India Gate!"*
2. **Weather Station** (`weather-events`) — *"Visibility 3.9 mi, 15.8°C!"*
3. **Road Sensor** (`sensor-events`) — *"Traffic speed dropped to 9.3 km/h!"*
4. **Microphone** (`audio-events`) — *"Loud 96 dB screech heard!"*
5. **Ambulance GPS** (`gps-events`) — *"AMB-01 is at Patel Chowk!"*

If all 5 talk straight into one database at once, everything gets tangled or lost. So we put two Big Data tools in the middle:

- **Apache Kafka = The Post Office / Conveyor Belts (`Topics`):**
  Instead of talking directly, every sensor drops its JSON message onto its own labeled conveyor belt (**Topic**).
  - **Partition (`0`):** Each topic can have multiple parallel lanes (`0, 1, 2...`). On one laptop we use **1 lane (`num_partitions=1`)**, so Partition is always `0`.
  - **Offset (`0, 1, 2, ... 4668`):** The serial/ticket number stamped on each message in that lane. Kafka remembers the last offset read so Spark & FastAPI never lose or duplicate messages.
- **Apache Spark Structured Streaming = The Live Combiner / Kitchen:**
  Spark reads Streams 1–4 (`cctv`, `weather`, `sensor`, `audio`) from Kafka *continuously*, matches events that happened at the **same time (`±30s`) and place (`±0.08°`)**, packs 8 numbers into one ML feature vector, and drops **1 clean combined message** onto the **`fused-events`** belt.

```text
  FastAPI Stream Loop (every ~2.5s)
     ├──▶ cctv-events     ─┐
     ├──▶ weather-events  ─┼──▶  PySpark 4.3 Structured Streaming  ──▶  fused-events (8-feature vector)
     ├──▶ sensor-events   ─┤      (2s bucket + ±30s + ±0.08° join)            │
     ├──▶ audio-events    ─┘                                                   ▼
     └──▶ gps-events ─────────────────────────────────────────────▶  FastAPI Consumer -> ML + Dijkstra
```

---

## 2. How Apache Kafka Code Works in CityPulse

### File 1: `kafka/kraft-local.properties` & `kafka/run_local_kafka.py` (Starting the Broker)

Older Kafka needed **ZooKeeper** (a second server). CityPulse runs **Kafka 4.1.2 in KRaft mode** (Kafka Raft), so **one single process** acts as both broker and controller:
- In [kafka/kraft-local.properties](../kafka/kraft-local.properties):
  - `process.roles=broker,controller` — KRaft single-node mode (no ZooKeeper).
  - `listeners=PLAINTEXT://:9092,CONTROLLER://:9093` — Port `9092` is where Python/Spark connect.
  - `num.partitions=1` — Every auto-created topic starts with 1 partition (`Partition 0`).
  - `log.dirs=.../data/kafka-kraft-logs` — Where Kafka saves messages on disk.

**Why [kafka/run_local_kafka.py](../kafka/run_local_kafka.py) exists:**
1. On Windows, Kafka's official `kafka-run-class.bat` builds a giant `CLASSPATH` string that exceeds `cmd.exe`'s **8,191-character limit** and crashes. `build_base_jvm_cmd()` (`L41`) runs `java.exe -cp tools/kafka/libs/*` directly instead.
2. `ensure_kraft_formatted()` (`L62`) formats `data/kafka-kraft-logs` with a random cluster UUID the first time you run it (`meta.properties`).
3. `run_broker_once()` (`L115`) watches Kafka's output; if a sudden laptop shutdown leaves a corrupt segment (`CorruptRecordException` / `OffsetIndex.mmap` / `KafkaStorageException`), it automatically clears stale logs + Spark checkpoint and cleanly restarts!

---

### File 2: `backend/kafka_bridge.py` (Python Talking to Kafka)

Let's walk through [backend/kafka_bridge.py](../backend/kafka_bridge.py) block by block:

1. **The 6 Topics (`TOPICS`, `L14–21`):**
   ```python
   TOPICS = [
       "cctv-events", "gps-events", "weather-events",
       "sensor-events", "audio-events", "fused-events",
   ]
   ```
2. **Topic Auto-Creation (`_ensure_topics()`, `L37–50`):**
   Connects via `KafkaAdminClient` and creates any missing topic with `NewTopic(name=t, num_partitions=1, replication_factor=1)`.
3. **Publishing Events (`publish(topic, key, payload)`, `L52–86`):**
   - Uses `KafkaProducer` with `json.dumps(value).encode("utf-8")` so every dictionary turns into UTF-8 JSON bytes.
   - `fut = self._producer.send(topic, key=key, value=payload)` followed by `rec_meta = fut.get(timeout=5)` waits for Kafka's acknowledgment and saves `rec_meta.partition` and `rec_meta.offset` into `self.topic_offsets[topic]`.
   - If Kafka isn't running, it catches the exception and returns `False` so FastAPI safely falls back to local replay mode without crashing.
4. **Consuming Events (`_consume_forever()`, `L99–142`):**
   - Subscribes a `KafkaConsumer(*TOPICS, group_id="citypulse-backend-v2", auto_offset_reset="latest")` in a background thread (`asyncio.to_thread`).
   - Whenever any topic — **especially Spark's `fused-events`** — receives a new message, it increments `self.messages_consumed`, updates `self.topic_offsets[record.topic]`, packages `{partition, offset, broker_timestamp_ms}`, and forwards it into `stream_engine.ingest_kafka_event()` on FastAPI's async event loop!

---

## 3. How Apache Spark Code Works (`spark/streaming_feature_join.py`)

[spark/streaming_feature_join.py](../spark/streaming_feature_join.py) is a **standalone PySpark 4.3 application** launched by `START_SYSTEM.bat`.

### Step A — Windows Compatibility Setup (`L23–83`, `L145–167`)
- **`_configure_windows_env()` (`L23`):** Points `PYSPARK_PYTHON` to Python 3.12 (using 8.3 short paths if spaces exist in the path) and locates JDK 24 (`JAVA_HOME`).
- **`_resolve_kafka_classpath()` (`L64`):** Downloads/loads `spark-sql-kafka-0-10_2.13:4.3.0` JARs into `data/ivy_cache/jars`.
- **Windows `WinLocalFileSystem` (`L145–167`):** Normally PySpark on Windows crashes looking for `winutils.exe` (`chmod` error). Passing `tools/hadoop-win/citypulse-winfs.jar` and setting `spark.hadoop.fs.file.impl = citypulse.hadoop.WinLocalFileSystem` lets Spark write streaming checkpoints natively on Windows!

### Step B — Defining the 4 Input Schemas (`L180–225`)
Kafka sends raw JSON text bytes. Spark needs exact column types (`StructType`) for **`cctv_schema`**, **`weather_schema`**, **`sensor_schema`**, and **`audio_schema`** so it can parse JSON into typed DataFrames.

### Step C — Reading Streams + Watermark + Time Buckets (`read_topic`, `L227–244`)
```python
spark.readStream.format("kafka")
    .option("subscribe", topic)
    .option("startingOffsets", "latest")
    ...
    .select(from_json(col("json_str"), schema).alias("d")).select("d.*")
    .withColumn("event_ts", to_timestamp(col("timestamp")))
    .withWatermark("event_ts", "2 minutes")
    .withColumn("time_bucket", expr("cast(floor(cast(event_ts as double) / 2.0) as long)"))
```
**What those 3 key lines mean for your viva:**
1. **`startingOffsets = "latest"`:** On startup, read live incoming messages (don't replay hours-old stale logs).
2. **`withWatermark("event_ts", "2 minutes")`:** Tells Spark how long to hold stream state in RAM waiting for slightly delayed packets (`2 minutes`), after which old state is safely evicted so memory never overflows!
3. **`time_bucket = floor(unix_timestamp / 2.0)`:** Rounds timestamps into **2-second BIGINT buckets** so events generated in the same ~2.5s tick get the same bucket key.

### Step D — 4-Way Spatial-Temporal Inner Join (`L254–348`)
Spark joins `raw_cctv` ⋈ `raw_weather` ⋈ `raw_sensor` ⋈ `raw_audio` in three stages (`cctv_weather` -> `cw_sensor` -> `joined_stream`):
- **Temporal Guard:** `left.time_bucket = right.time_bucket` **AND** `left.event_ts` within **`±30 seconds`** of `right.event_ts`.
- **Spatial Guard (CCTV + Weather, `L261–262`):**
  `abs(cctv.lat - weather.lat) <= 0.08 AND abs(cctv.lng - weather.lng) <= 0.08` (~8–9 km Central Delhi bounding box).

### Step E — MLlib `VectorAssembler` & Writing to `fused-events` (`L350–392`)
1. **`VectorAssembler` (`L351–357`):**
   Combines 8 numeric columns (`temperature_f`, `humidity_pct`, `visibility_mi`, `wind_speed_mph`, `precipitation_in`, `observed_speed_kmh`, `acoustic_peak_db`, `cctv_anomaly`) into one ML feature vector (`vector_size = 8`).
2. **`writeStream` (`L380–389`):**
   Serializes the joined record with `to_json(struct(...))` and writes every `3 seconds` (`trigger(processingTime="3 seconds")`) back to Kafka topic **`fused-events`**, saving micro-batch progress in `data/spark_checkpoints/fused_events_v2` (auto-clearing broken partial checkpoints missing `metadata` at `L375–377`).

### Why `1670 published` = `334 joined vectors` in the UI:
Each loop tick publishes **5 messages** (1 per topic: `cctv`, `weather`, `sensor`, `audio`, `gps`). Spark joins 4 of them into **1 `fused-events` vector**. So:
`334 ticks × 5 Kafka topics = 1,670 published` -> `334 Spark joined vectors`!
