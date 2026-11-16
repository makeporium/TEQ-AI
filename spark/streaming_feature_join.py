"""
Apache Spark Structured Streaming Pipeline for CityPulse
Performs stream-stream spatial-temporal join between CCTV video anomaly detections
and meteorological weather sensor readings over rolling watermarked windows.
Assembles feature vectors using Spark MLlib VectorAssembler for ML inference serving.

Execution:
    spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.13:4.3.0 spark/streaming_feature_join.py
"""

import os
from pyspark.sql import SparkSession
from pyspark.sql.functions import from_json, col, expr, to_json, struct, concat_ws, lit
from pyspark.sql.types import StructType, StructField, StringType, DoubleType, IntegerType, BooleanType, TimestampType
from pyspark.ml.feature import VectorAssembler

def create_spark_streaming_pipeline():
    # 1. Initialize SparkSession with Kafka streaming support
    spark = SparkSession.builder \
        .appName("CityPulse-SpatialTemporal-FeatureJoin") \
        .master("local[*]") \
        .config("spark.sql.shuffle.partitions", "4") \
        .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")
    print("[*] PySpark Structured Streaming Session initialized.")

    # 2. Schemas for Kafka Topics
    # Schema for 'cctv-events'
    cctv_schema = StructType([
        StructField("camera_id", StringType(), True),
        StructField("timestamp", TimestampType(), True),
        StructField("lat", DoubleType(), True),
        StructField("lng", DoubleType(), True),
        StructField("yolo_detected_vehicles", IntegerType(), True),
        StructField("anomaly_score", DoubleType(), True),
        StructField("collision_flag", BooleanType(), True)
    ])

    # Schema for 'weather-events'
    weather_schema = StructType([
        StructField("station_id", StringType(), True),
        StructField("timestamp", TimestampType(), True),
        StructField("lat", DoubleType(), True),
        StructField("lng", DoubleType(), True),
        StructField("temperature_f", DoubleType(), True),
        StructField("humidity_pct", DoubleType(), True),
        StructField("visibility_mi", DoubleType(), True),
        StructField("wind_speed_mph", DoubleType(), True),
        StructField("precipitation_in", DoubleType(), True)
    ])

    # Schema for 'audio-events' (Acoustic Crash Decibels & Sirens)
    audio_schema = StructType([
        StructField("mic_id", StringType(), True),
        StructField("location", StringType(), True),
        StructField("timestamp", TimestampType(), True),
        StructField("ambient_db", DoubleType(), True),
        StructField("peak_db", DoubleType(), True),
        StructField("peak_freq_hz", DoubleType(), True),
        StructField("acoustic_signature", StringType(), True),
        StructField("siren_detected", BooleanType(), True),
        StructField("anomaly_flag", BooleanType(), True)
    ])

    # 3. Read Stream from Kafka (or socket simulation)
    KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")

    print(f"[*] Subscribing to Kafka streams at {KAFKA_BOOTSTRAP}...")
    
    # Read raw CCTV stream
    raw_cctv = spark.readStream \
        .format("kafka") \
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP) \
        .option("subscribe", "cctv-events") \
        .option("startingOffsets", "latest") \
        .load() \
        .selectExpr("CAST(value AS STRING) as json_str") \
        .select(from_json(col("json_str"), cctv_schema).alias("cctv")) \
        .select("cctv.*") \
        .withWatermark("timestamp", "10 minutes") \
        .alias("cctv")

    # Read raw Weather stream
    raw_weather = spark.readStream \
        .format("kafka") \
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP) \
        .option("subscribe", "weather-events") \
        .option("startingOffsets", "latest") \
        .load() \
        .selectExpr("CAST(value AS STRING) as json_str") \
        .select(from_json(col("json_str"), weather_schema).alias("weather")) \
        .select("weather.*") \
        .withWatermark("timestamp", "10 minutes") \
        .alias("weather")

    # Read raw Audio stream (Acoustic Sensors)
    raw_audio = spark.readStream \
        .format("kafka") \
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP) \
        .option("subscribe", "audio-events") \
        .option("startingOffsets", "latest") \
        .load() \
        .selectExpr("CAST(value AS STRING) as json_str") \
        .select(from_json(col("json_str"), audio_schema).alias("audio")) \
        .select("audio.*") \
        .withWatermark("timestamp", "10 minutes") \
        .alias("audio")

    # 4. Stream-Stream Spatial-Temporal Join (CCTV + Weather + Audio)
    # Condition: Timestamps within 5 minutes AND spatial distance approx < 0.005 degrees (~500m)
    cctv_weather = raw_cctv.join(
        raw_weather,
        expr("""
            cctv.timestamp >= weather.timestamp - interval 5 minutes AND
            cctv.timestamp <= weather.timestamp + interval 5 minutes AND
            abs(cctv.lat - weather.lat) <= 0.005 AND
            abs(cctv.lng - weather.lng) <= 0.005
        """),
        "inner"
    )

    joined_stream = cctv_weather.join(
        raw_audio,
        expr("""
            cctv.timestamp >= audio.timestamp - interval 5 minutes AND
            cctv.timestamp <= audio.timestamp + interval 5 minutes
        """),
        "left_outer"
    ).select(
        col("cctv.camera_id").alias("camera_id"),
        col("cctv.timestamp").alias("event_time"),
        col("cctv.lat").alias("lat"),
        col("cctv.lng").alias("lng"),
        col("cctv.anomaly_score").alias("cctv_anomaly"),
        col("cctv.collision_flag").alias("cctv_collision"),
        col("audio.peak_db").alias("acoustic_peak_db"),
        col("audio.acoustic_signature").alias("acoustic_signature"),
        col("weather.temperature_f").alias("temperature_f"),
        col("weather.humidity_pct").alias("humidity_pct"),
        col("weather.visibility_mi").alias("visibility_mi"),
        col("weather.wind_speed_mph").alias("wind_speed_mph"),
        col("weather.precipitation_in").alias("precipitation_in")
    )

    # 5. Feature Vector Assembly with Spark MLlib
    feature_cols = [
        "temperature_f", "humidity_pct", "visibility_mi", 
        "wind_speed_mph", "precipitation_in"
    ]
    assembler = VectorAssembler(inputCols=feature_cols, outputCol="features")
    assembled_stream = assembler.transform(joined_stream)

    # 6. Write fused records to a real Kafka topic. FastAPI consumes this topic.
    fused_for_kafka = assembled_stream.select(
        concat_ws("-", lit("fused"), col("camera_id"), col("event_time").cast("string")).alias("key"),
        to_json(struct(
            col("camera_id"), col("event_time"), col("lat"), col("lng"),
            col("cctv_anomaly"), col("cctv_collision"),
            col("acoustic_peak_db"), col("acoustic_signature"),
            col("temperature_f"), col("humidity_pct"), col("visibility_mi"),
            col("wind_speed_mph"), col("precipitation_in")
        )).alias("value")
    ).selectExpr("CAST(key AS STRING)", "CAST(value AS STRING)")

    checkpoint_dir = os.getenv("SPARK_CHECKPOINT_DIR", "data/spark_checkpoints/fused_events")
    query = fused_for_kafka.writeStream \
        .format("kafka") \
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP) \
        .option("topic", "fused-events") \
        .option("checkpointLocation", checkpoint_dir) \
        .outputMode("append") \
        .trigger(processingTime="10 seconds") \
        .start()

    print("[+] PySpark pipeline active: cctv/weather/audio -> fused-events Kafka topic.")
    return query

if __name__ == "__main__":
    try:
        q = create_spark_streaming_pipeline()
        q.awaitTermination()
    except Exception as e:
        print(f"[!] Spark execution note: {e}")
        print("[*] To run with active Kafka cluster: spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.13:4.3.0 spark/streaming_feature_join.py")
