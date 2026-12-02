"""
Apache Spark Structured Streaming Pipeline for CityPulse
Performs real-time spatial-temporal stream-stream join between:
- cctv-events (YOLOv8 camera detections)
- weather-events (Open-Meteo Delhi weather readings)
- sensor-events (corridor traffic speed observations)
- audio-events (acoustic/siren telemetry)

Assembles feature vectors with Spark MLlib VectorAssembler and publishes joined
records to the Kafka topic 'fused-events' for FastAPI / ML decisioning.

Runs natively on Windows (via tools/hadoop-win/citypulse-winfs.jar & JDK 24)
or Linux/Docker:
    python spark/streaming_feature_join.py
"""

import glob
import os
import sys
import json


def _configure_windows_env():
    """Ensure PySpark finds Python 3.12 and JDK on Windows without broken JAVA_HOME."""
    # Use MS-DOS 8.3 short path on Windows when available so spark-submit cmd scripts never split spaces
    exe = sys.executable
    if os.name == "nt" and " " in exe:
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(512)
            if ctypes.windll.kernel32.GetShortPathNameW(exe, buf, 512):
                exe = buf.value
        except Exception:
            pass
    os.environ["PYSPARK_PYTHON"] = exe
    os.environ["PYSPARK_DRIVER_PYTHON"] = exe

    java_home = os.environ.get("JAVA_HOME", "")
    if not java_home or not os.path.exists(java_home):
        for candidate in [r"C:\Program Files\Java\jdk-24", r"C:\Program Files\Java\jdk-21", r"C:\Program Files\Java\jdk-17"]:
            if os.path.exists(candidate):
                os.environ["JAVA_HOME"] = candidate
                os.environ["PATH"] = os.path.join(candidate, "bin") + os.pathsep + os.environ.get("PATH", "")
                break

    if not os.environ.get("SPARK_HOME"):
        try:
            import importlib.util
            spec = importlib.util.find_spec("pyspark")
            if spec and spec.origin:
                os.environ["SPARK_HOME"] = os.path.dirname(spec.origin)
        except Exception:
            pass


_configure_windows_env()

from pyspark.sql import SparkSession
from pyspark.sql.functions import from_json, col, expr, to_json, struct, concat_ws, lit, to_timestamp
from pyspark.sql.types import StructType, StructField, StringType, DoubleType, IntegerType, BooleanType
from pyspark.ml.feature import VectorAssembler


def _resolve_kafka_classpath(ivy_dir: str) -> list[str]:
    """Return local cached spark-sql-kafka JARs (resolving via Ivy CLI first if missing)."""
    jars_dir = os.path.join(ivy_dir, "jars")
    os.makedirs(jars_dir, exist_ok=True)
    jars = sorted(glob.glob(os.path.join(jars_dir, "*.jar")))
    has_kafka = any("spark-sql-kafka" in os.path.basename(p) for p in jars)
    if not has_kafka:
        import subprocess
        ivy_jars = glob.glob(os.path.join(os.environ.get("SPARK_HOME", ""), "jars", "ivy-*.jar"))
        if ivy_jars:
            java_bin = os.path.join(os.environ.get("JAVA_HOME", ""), "bin", "java")
            subprocess.run([
                java_bin, "-jar", ivy_jars[0],
                "-dependency", "org.apache.spark", "spark-sql-kafka-0-10_2.13", "4.3.0",
                "-retrieve", os.path.join(jars_dir, "[organisation]_[artifact]-[revision](-[classifier]).[ext]"),
                "-cache", os.path.join(ivy_dir, "cache"),
            ], check=False)
            jars = sorted(glob.glob(os.path.join(jars_dir, "*.jar")))
    return jars


def _ensure_kafka_topics_ready(bootstrap_servers: str, timeout_sec: float = 45.0) -> None:
    """Wait for Kafka broker readiness and create required input/output topics before Spark subscribes."""
    import time
    from kafka.admin import KafkaAdminClient, NewTopic
    from kafka.errors import TopicAlreadyExistsError

    required_topics = [
        "cctv-events",
        "weather-events",
        "sensor-events",
        "audio-events",
        "fused-events",
    ]
    deadline = time.time() + timeout_sec
    last_err = None
    while time.time() < deadline:
        admin = None
        try:
            admin = KafkaAdminClient(bootstrap_servers=bootstrap_servers, request_timeout_ms=5000)
            existing = set(admin.list_topics())
            missing = [
                NewTopic(name=t, num_partitions=1, replication_factor=1)
                for t in required_topics
                if t not in existing
            ]
            if missing:
                try:
                    admin.create_topics(new_topics=missing, validate_only=False)
                    print(f"[*] Created missing Kafka topics for Spark: {[t.name for t in missing]}")
                except TopicAlreadyExistsError:
                    pass
            return
        except Exception as exc:
            last_err = exc
            time.sleep(2.0)
        finally:
            if admin is not None:
                try:
                    admin.close()
                except Exception:
                    pass
    print(f"[WARN] Kafka topics pre-flight timed out ({last_err}); continuing to Spark session.")


def create_spark_streaming_pipeline():
    _configure_windows_env()
    KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    _ensure_kafka_topics_ready(KAFKA_BOOTSTRAP)
    ivy_dir = os.path.abspath("data/ivy_cache")
    os.makedirs(ivy_dir, exist_ok=True)
    winfs_jar = os.path.abspath("tools/hadoop-win/citypulse-winfs.jar")

    builder = (
        SparkSession.builder
        .appName("CityPulse-SpatialTemporal-FeatureJoin")
        .master("local[2]")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.ui.enabled", "false")
    )

    if os.name == "nt":
        # Pass WinLocalFileSystem + Kafka connector JARs directly on extraClassPath
        # so SparkContext never calls SparkContext.addFile() -> FileUtil.chmod() -> winutils.exe
        cp_jars = []
        if os.path.exists(winfs_jar):
            cp_jars.append(winfs_jar)
        cp_jars.extend(_resolve_kafka_classpath(ivy_dir))
        if cp_jars:
            cp_str = os.pathsep.join(cp_jars)
            builder = (
                builder
                .config("spark.driver.extraClassPath", cp_str)
                .config("spark.executor.extraClassPath", cp_str)
            )
        if os.path.exists(winfs_jar):
            builder = (
                builder
                .config("spark.hadoop.fs.file.impl", "citypulse.hadoop.WinLocalFileSystem")
                .config(
                    "spark.sql.streaming.checkpointFileManagerClass",
                    "org.apache.spark.sql.execution.streaming.checkpointing.FileSystemBasedCheckpointFileManager",
                )
            )
    else:
        builder = (
            builder
            .config("spark.jars.packages", "org.apache.spark:spark-sql-kafka-0-10_2.13:4.3.0")
            .config("spark.jars.ivy", ivy_dir)
        )

    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    print(f"[*] PySpark {spark.version} Structured Streaming Session initialized (Kafka={KAFKA_BOOTSTRAP}).")

    # Schemas matching backend/kafka_consumer.py & kafka_producer_simulator.py
    cctv_schema = StructType([
        StructField("camera_id", StringType(), True),
        StructField("video_file", StringType(), True),
        StructField("frame_num", IntegerType(), True),
        StructField("timestamp", StringType(), True),
        StructField("lat", DoubleType(), True),
        StructField("lng", DoubleType(), True),
        StructField("road", StringType(), True),
        StructField("vehicles_detected", IntegerType(), True),
        StructField("anomaly_score", DoubleType(), True),
        StructField("collision_flag", BooleanType(), True),
    ])

    weather_schema = StructType([
        StructField("station_id", StringType(), True),
        StructField("timestamp", StringType(), True),
        StructField("lat", DoubleType(), True),
        StructField("lng", DoubleType(), True),
        StructField("temperature_f", DoubleType(), True),
        StructField("humidity_pct", DoubleType(), True),
        StructField("visibility_mi", DoubleType(), True),
        StructField("wind_speed_mph", DoubleType(), True),
        StructField("precipitation_in", DoubleType(), True),
    ])

    sensor_schema = StructType([
        StructField("sensor_id", StringType(), True),
        StructField("corridor", StringType(), True),
        StructField("lat", DoubleType(), True),
        StructField("lng", DoubleType(), True),
        StructField("timestamp", StringType(), True),
        StructField("observed_speed_kmh", DoubleType(), True),
        StructField("speed_drop_pct", DoubleType(), True),
    ])

    audio_schema = StructType([
        StructField("mic_id", StringType(), True),
        StructField("location", StringType(), True),
        StructField("timestamp", StringType(), True),
        StructField("ambient_db", DoubleType(), True),
        StructField("peak_db", DoubleType(), True),
        StructField("peak_freq_hz", DoubleType(), True),
        StructField("acoustic_signature", StringType(), True),
        StructField("siren_detected", BooleanType(), True),
        StructField("anomaly_flag", BooleanType(), True),
    ])

    def read_topic(topic: str, schema: StructType, alias_name: str):
        return (
            spark.readStream
            .format("kafka")
            .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
            .option("subscribe", topic)
            .option("startingOffsets", "latest")
            .option("failOnDataLoss", "false")
            .load()
            .selectExpr("CAST(value AS STRING) as json_str")
            .select(from_json(col("json_str"), schema).alias("d"))
            .select("d.*")
            .withColumn("event_ts", to_timestamp(col("timestamp")))
            .filter(col("event_ts").isNotNull())
            .withWatermark("event_ts", "2 minutes")
            .withColumn("time_bucket", expr("cast(floor(cast(event_ts as double) / 2.0) as long)"))
            .alias(alias_name)
        )

    raw_cctv = read_topic("cctv-events", cctv_schema, "cctv")
    raw_weather = read_topic("weather-events", weather_schema, "weather")
    raw_sensor = read_topic("sensor-events", sensor_schema, "sensor")
    raw_audio = read_topic("audio-events", audio_schema, "audio")

    # Inner spatial-temporal join across all 4 live telemetry streams
    # Uses 15-second BIGINT epoch bucket equality key + event-time range + spatial distance bounds,
    # dropping right-side event_ts/time_bucket after each join so only 1 watermarked event_ts remains.
    cctv_weather = (
        raw_cctv.join(
            raw_weather,
            expr("""
                cctv.time_bucket = weather.time_bucket AND
                cctv.event_ts >= weather.event_ts - interval 30 seconds AND
                cctv.event_ts <= weather.event_ts + interval 30 seconds AND
                abs(cctv.lat - weather.lat) <= 0.08 AND
                abs(cctv.lng - weather.lng) <= 0.08
            """),
            "inner",
        )
        .select(
            col("cctv.camera_id").alias("camera_id"),
            col("cctv.video_file").alias("video_file"),
            col("cctv.frame_num").alias("frame_num"),
            col("cctv.road").alias("road"),
            col("cctv.lat").alias("lat"),
            col("cctv.lng").alias("lng"),
            col("cctv.vehicles_detected").alias("vehicles_detected"),
            col("cctv.anomaly_score").alias("anomaly_score"),
            col("cctv.collision_flag").alias("collision_flag"),
            col("cctv.event_ts").alias("event_ts"),
            col("cctv.time_bucket").alias("time_bucket"),
            col("weather.temperature_f").alias("temperature_f"),
            col("weather.humidity_pct").alias("humidity_pct"),
            col("weather.visibility_mi").alias("visibility_mi"),
            col("weather.wind_speed_mph").alias("wind_speed_mph"),
            col("weather.precipitation_in").alias("precipitation_in"),
        )
        .alias("cw")
    )

    cw_sensor = (
        cctv_weather.join(
            raw_sensor,
            expr("""
                cw.time_bucket = sensor.time_bucket AND
                cw.event_ts >= sensor.event_ts - interval 30 seconds AND
                cw.event_ts <= sensor.event_ts + interval 30 seconds
            """),
            "inner",
        )
        .select(
            col("cw.camera_id").alias("camera_id"),
            col("cw.video_file").alias("video_file"),
            col("cw.frame_num").alias("frame_num"),
            col("cw.road").alias("road"),
            col("cw.lat").alias("lat"),
            col("cw.lng").alias("lng"),
            col("cw.vehicles_detected").alias("vehicles_detected"),
            col("cw.anomaly_score").alias("anomaly_score"),
            col("cw.collision_flag").alias("collision_flag"),
            col("cw.event_ts").alias("event_ts"),
            col("cw.time_bucket").alias("time_bucket"),
            col("cw.temperature_f").alias("temperature_f"),
            col("cw.humidity_pct").alias("humidity_pct"),
            col("cw.visibility_mi").alias("visibility_mi"),
            col("cw.wind_speed_mph").alias("wind_speed_mph"),
            col("cw.precipitation_in").alias("precipitation_in"),
            col("sensor.observed_speed_kmh").alias("observed_speed_kmh"),
            col("sensor.speed_drop_pct").alias("speed_drop_pct"),
        )
        .alias("cws")
    )

    joined_stream = cw_sensor.join(
        raw_audio,
        expr("""
            cws.time_bucket = audio.time_bucket AND
            cws.event_ts >= audio.event_ts - interval 30 seconds AND
            cws.event_ts <= audio.event_ts + interval 30 seconds
        """),
        "inner",
    ).select(
        col("cws.camera_id").alias("camera_id"),
        col("cws.video_file").alias("video_file"),
        col("cws.frame_num").alias("frame_num"),
        col("cws.road").alias("road"),
        col("cws.event_ts").cast("string").alias("event_time"),
        col("cws.lat").alias("lat"),
        col("cws.lng").alias("lng"),
        col("cws.vehicles_detected").alias("vehicles_detected"),
        col("cws.anomaly_score").alias("cctv_anomaly"),
        col("cws.collision_flag").alias("cctv_collision"),
        col("cws.observed_speed_kmh").alias("observed_speed_kmh"),
        col("cws.speed_drop_pct").alias("speed_drop_pct"),
        col("audio.peak_db").alias("acoustic_peak_db"),
        col("audio.acoustic_signature").alias("acoustic_signature"),
        col("cws.temperature_f").alias("temperature_f"),
        col("cws.humidity_pct").alias("humidity_pct"),
        col("cws.visibility_mi").alias("visibility_mi"),
        col("cws.wind_speed_mph").alias("wind_speed_mph"),
        col("cws.precipitation_in").alias("precipitation_in"),
    )

    # Assemble feature vector with Spark MLlib VectorAssembler
    feature_cols = [
        "temperature_f", "humidity_pct", "visibility_mi",
        "wind_speed_mph", "precipitation_in",
        "observed_speed_kmh", "acoustic_peak_db", "cctv_anomaly"
    ]
    assembler = VectorAssembler(inputCols=feature_cols, outputCol="features", handleInvalid="keep")
    assembled_stream = assembler.transform(joined_stream)

    fused_for_kafka = assembled_stream.select(
        concat_ws("-", lit("fused"), col("camera_id"), col("event_time")).alias("key"),
        to_json(struct(
            col("camera_id"), col("video_file"), col("frame_num"), col("road"),
            col("event_time"), col("lat"), col("lng"),
            col("vehicles_detected"), col("cctv_anomaly"), col("cctv_collision"),
            col("observed_speed_kmh"), col("speed_drop_pct"),
            col("acoustic_peak_db"), col("acoustic_signature"),
            col("temperature_f"), col("humidity_pct"), col("visibility_mi"),
            col("wind_speed_mph"), col("precipitation_in"),
            lit(len(feature_cols)).alias("vector_size")
        )).alias("value"),
    ).selectExpr("CAST(key AS STRING)", "CAST(value AS STRING)")

    import shutil
    checkpoint_dir = os.path.abspath(os.getenv("SPARK_CHECKPOINT_DIR", "data/spark_checkpoints/fused_events_v2"))
    if os.path.exists(checkpoint_dir) and not os.path.exists(os.path.join(checkpoint_dir, "metadata")):
        print(f"[!] Clearing inconsistent Spark checkpoint (missing metadata): {checkpoint_dir}")
        shutil.rmtree(checkpoint_dir, ignore_errors=True)
    os.makedirs(checkpoint_dir, exist_ok=True)

    query = (
        fused_for_kafka.writeStream
        .format("kafka")
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
        .option("topic", "fused-events")
        .option("checkpointLocation", checkpoint_dir)
        .outputMode("append")
        .trigger(processingTime="3 seconds")
        .start()
    )

    print("[+] PySpark Structured Streaming active: cctv + weather + sensor + audio -> fused-events Kafka topic!")
    return query


if __name__ == "__main__":
    try:
        q = create_spark_streaming_pipeline()
        q.awaitTermination()
    except Exception as e:
        print(f"[!] Spark execution error: {e}")
        sys.exit(1)
