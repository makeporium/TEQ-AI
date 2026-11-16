# Running the Genuine Kafka and Spark Pipeline

## What this enables

With the broker and Spark job running, the path becomes:

```text
recorded CCTV replay + live weather
  -> Kafka cctv-events and weather-events
  -> Spark joins them and writes fused-events
  -> FastAPI Kafka consumer
  -> SQLite, WebSocket, React dashboard
```

The input is still recorded CCTV replay, not a real city camera. The output is still a possible collision that requires human review. Those limits remain visible in the dashboard.

## Requirements

1. Docker Desktop must be installed, running, and allowed to use Linux containers.
2. Java 17 or 21 is recommended for Spark. This computer has Java 24, which did not complete a local Spark smoke test, so install an LTS JDK before relying on Spark here.
3. Run `python -m pip install -r requirements.txt` once. Kafka Python and PySpark are included.

## Terminal 1 - Start Kafka

```powershell
docker compose -f kafka/docker-compose.yml up -d
```

Wait until Kafka is running. Kafdrop should then be available at `http://localhost:9000`.

## Terminal 2 - Start Spark

For the installed PySpark 4.3 runtime, use the matching Kafka connector:

```powershell
$sparkHome = python -c "import os, pyspark; print(os.path.dirname(pyspark.__file__))"
& "$sparkHome\bin\spark-submit.cmd" --packages org.apache.spark:spark-sql-kafka-0-10_2.13:4.3.0 spark/streaming_feature_join.py
```

The first run downloads the connector. It writes checkpoint data to `data/spark_checkpoints/fused_events` and publishes joined events to `fused-events`.

## Terminal 3 - Start the backend in genuine mode

```powershell
$env:KAFKA_ENABLED = 'true'
$env:KAFKA_BOOTSTRAP_SERVERS = 'localhost:9092'
$env:SPARK_ENABLED = 'true'
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

## Terminal 4 - Start the frontend

```powershell
npm run dev
```

## How to verify it honestly

1. Open `http://127.0.0.1:8000/api/health`. It should report `kafka_connected: true`.
2. Open Kafdrop and confirm messages appear in `cctv-events`, `weather-events`, and `fused-events`.
3. Open the pipeline inspector. A brokered message should show a real partition and offset, not `null`.
4. Change the CCTV video. A qualifying heuristic event should appear as source `apache_spark_fused_event` when Spark mode is enabled.
5. Stop the backend, let messages continue, restart it, and confirm the consumer group resumes from Kafka offsets.

## If it fails

- `docker` not found: install/start Docker Desktop first.
- Spark fails before starting: install Java 17/21 and set `JAVA_HOME` to that JDK.
- Kafka connection refused: wait for `docker compose ... up -d` to finish; check port 9092.
- No fused messages: inspect the Spark terminal and verify the connector version matches your PySpark version.
