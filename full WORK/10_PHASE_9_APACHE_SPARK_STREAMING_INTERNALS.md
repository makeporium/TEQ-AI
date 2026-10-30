# Module 10: Apache Spark Streaming Internals (Phase 9)

> *"Before you stream data, you must understand what Apache Spark actually is:  
> What is distributed computing? Why did MapReduce fail? What is an RDD?  
> Once you understand how Spark executes memory-mapped plans across a cluster of computers, streaming becomes second nature."*

---

## 0. What is Distributed Computing & What is Apache Spark? (From Absolute Zero)

### A. The Limit of a Single Computer (Vertical Scaling vs. Horizontal Scaling)
If you have **100 Gigabytes** of CCTV and sensor data flowing into your city servers every hour:
- **Vertical Scaling (Scale-Up):** Buy a more expensive laptop/server with 128 GB RAM and 32 CPU cores.  
  *Limit:* A computer can only have so much RAM and CPU. Eventually, you hit physical hardware limits and costs skyrocket exponentially.
- **Horizontal Scaling (Scale-Out):** Connect **10 cheap $500 computers** together over a local network to form a **Cluster**. Together, they have 160 GB RAM and 40 CPU cores!

```
                    [ 100 GB Telemetry Stream ]
                                 |
        +------------------------+------------------------+
        |                        |                        |
        v                        v                        v
 [ Worker Node 1 ]        [ Worker Node 2 ]        [ Worker Node 3 ]
  Processes 33 GB          Processes 33 GB          Processes 33 GB
```

### B. The History: Why Hadoop MapReduce Was Replaced by Spark
In 2006, **Apache Hadoop MapReduce** was the first open-source system to allow distributed computing on commodity clusters.  
**The Fatal Flaw of MapReduce:** Every single step (*Map* and *Reduce*) had to **write its intermediate output to physical hard drives (HDFS)**.
- If you ran an iterative machine learning algorithm with 20 training loops, Hadoop wrote to disk 20 times and read from disk 20 times!
- Disk I/O was a brutal bottleneck; jobs took hours or days.

### C. The Spark Revolution (Matei Zaharia at UC Berkeley AMPLab, 2009)
**Apache Spark** was invented with a simple, revolutionary insight:  
**Instead of writing intermediate data to disk, keep intermediate data in RAM across the entire cluster!**
- Spark runs iterative algorithms **10x to 100x faster than Hadoop MapReduce**.
- It provides a unified engine: SQL queries, streaming, machine learning, and graph processing all run on the same platform.

---

## 1. The Core Abstraction: What is an RDD (Resilient Distributed Dataset)?

An **RDD** is the foundational building block of Apache Spark. Let's break down each word:

```
R - Resilient:   If a worker computer crashes or catches fire mid-computation,
                 Spark automatically recomputes the lost data partition from memory
                 lineage without restarting the whole job!

D - Distributed: The dataset is split into "Partitions" spread across multiple machines in the cluster.

D - Dataset:     An immutable, partitioned collection of records (tuples, objects, numbers).
```

### Transformations vs. Actions & The Power of "Lazy Evaluation"
Spark does **NOT** execute your code line-by-line when you write it!

```
rdd = sc.textFile("sensor_logs.txt")   # Transformation 1 (Spark does NOTHING)
clean_rdd = rdd.filter(lambda x: x != "") # Transformation 2 (Spark does NOTHING)
speeds = clean_rdd.map(extract_speed)     # Transformation 3 (Spark does NOTHING)

total_count = speeds.count()           # ACTION! Spark finally wakes up!
```

1. **Transformations (e.g., `map()`, `filter()`, `groupByKey()`):** These are **Lazy**. Spark merely records your instructions into a mathematical recipe called a **DAG (Directed Acyclic Graph)**.
2. **Actions (e.g., `count()`, `collect()`, `saveAsTextFile()`):** An Action triggers the Spark engine. Spark's Catalyst Optimizer reviews the entire DAG, simplifies redundant operations, compiles optimized bytecode, and distributes the tasks to worker nodes!

---

## 2. From RDDs to DataFrames & Spark SQL

While RDDs were powerful, they treated data as opaque Java objects. The JVM spent huge amounts of memory on object headers and garbage collection.

In modern Spark (v2.0+), we use **DataFrames**:
- **Schema-Aware:** DataFrames know that column 1 is a `StringType` and column 2 is a `DoubleType`.
- **Catalyst Optimizer:** Automatically reorders filter and join operations for maximum efficiency (e.g., applying `filter()` before an expensive `join()`).
- **Tungsten Engine:** Stores data in compact off-heap binary memory format, bypassing JVM garbage collection pauses completely.

---

## 3. The 5 Components of the Apache Spark Ecosystem

```
+-----------------------------------------------------------------------------------------------+
|                                  THE APACHE SPARK ECOSYSTEM                                    |
+-----------------------------------------------------------------------------------------------+
|  1. Spark SQL & DataFrames:     Structured relational queries, optimized by Catalyst.        |
|  2. Spark Structured Streaming: Continuous & micro-batch stream processing (Used in TEQ).     |
|  3. MLlib:                      Distributed machine learning (Random Forests, K-Means, PCA).  |
|  4. GraphX:                     Distributed graph algorithms (PageRank, Triangle Counting).   |
+-----------------------------------------------------------------------------------------------+
|  [ SPARK CORE ]: Memory management, task scheduling, fault recovery, and cluster coordination|
+-----------------------------------------------------------------------------------------------+
```

---

## 4. Why Spark in TEQ? (Stream Processing & The 30-Second Micro-Batch)

In our city platform, raw sensor pings arrive constantly:
- Video cameras produce bounding box alerts.
- GPS trackers ping locations every second.
- Loop sensors record vehicle counts.

### Pure Streaming (Flink) vs. Micro-Batching (Spark)
```
Pure Event-at-a-time (e.g., Apache Flink):
[ Event ] ---> [ Worker ] ---> [ Output ]
- Latency: Sub-10 milliseconds.
- Overhead: Extremely high per-record coordination overhead.

Micro-Batch Streaming (Apache Spark Structured Streaming - TEQ Choice):
[ 30-Second Micro-Batch Buffer ]
[ Event 1, Event 2, ..., Event 50,000 ] ---> [ Catalyst Optimizer & Tungsten Engine ] ---> [ Batch Output ]
- Latency: 500ms to 30 seconds (configurable trigger).
- Throughput: Massive (millions of records/sec).
- Fault Tolerance: Trivial—if a micro-batch fails, Spark replays the batch from the Kafka offset!
```

In municipal emergency response, **we do not need sub-millisecond dispatch**. A human operator or an ambulance driver reacts on a scale of seconds. A **30-second micro-batch window** allows Spark to collect sensor pings from 1,000 cameras simultaneously and calculate true average regional road speeds with mathematical stability.

---

## 5. Spark Cluster Architecture: Driver, Executors & Memory Layout

```
                  +--------------------------------+
                  | Spark Driver (Master Process)  |
                  | - Creates SparkSession         |
                  | - Builds Logical Execution Plan|
                  | - Schedules DAG Tasks          |
                  +--------------------------------+
                                  |
                   [ Cluster Manager (Local/YARN) ]
                                  |
            +---------------------+---------------------+
            |                                           |
            v                                           v
+-----------------------+                   +-----------------------+
| Executor 1 (Worker)   |                   | Executor 2 (Worker)   |
| - JVM Process         |                   | - JVM Process         |
| - Tasks running on CPU|                   | - Tasks running on CPU|
| - In-Memory RDD Cache |                   | - In-Memory RDD Cache |
+-----------------------+                   +-----------------------+
```

### The JVM Memory Breakdown inside an Executor:
1. **Reserved Memory (300 MB):** Internal Spark engine tasks.
2. **User Memory (40%):** User data structures and custom Python UDFs.
3. **Spark Memory Pool (60%):**
   - **Storage Memory (50%):** Cached DataFrames and broadcast variables.
   - **Execution Memory (50%):** In-memory shuffle buffers, hash tables for joins, and sort buffers.

---

## 6. Event Time vs. Processing Time: The Distributed Time Trap

What happens when an ambulance driving through an underpass loses 4G connectivity for 45 seconds?

```
Real Event Time:      14:00:00 (Ambulance hits pothole at GPS coordinate)
Network Disconnect:   (Offline for 45 seconds...)
System Ingestion:     14:00:45 (Message finally arrives at Kafka broker)
Processing Time:      14:00:47 (Spark micro-batch executes)
```

- **Processing Time:** The wall-clock time of the server running Spark ($14:00:47$).
- **Event Time:** The actual timestamp embedded inside the GPS sensor payload ($14:00:00$).

**Critical Rule:** In traffic analytics, you must **always window and aggregate by Event Time**, never Processing Time! Otherwise, delayed packets distort the chronological sequence of traffic flow.

---

## 7. Watermarking & State Store Garbage Collection

If you group telemetry by 5-minute sliding event-time windows:
$$\text{Window: } [14:00 - 14:05], \quad [14:05 - 14:10]$$
How long must Spark keep the $[14:00 - 14:05]$ window in memory?  
What if a sensor packet from 3 days ago suddenly arrives?  
If Spark keeps every past window in memory forever, **it will run out of RAM and crash**.

### The Watermark Solution:
A **Watermark** tells Spark how late data is allowed to be:
```python
df.withWatermark("timestamp", "10 minutes")
```
- Spark tracks the maximum event time seen so far: $T_{max} = 14:20$.
- The watermark threshold is: $T_{watermark} = T_{max} - 10\text{ mins} = 14:10$.
- **Rule:** Any incoming packet with an Event Time older than $14:10$ is permanently dropped.
- Spark safely flushes the state for all windows older than $14:10$, freeing up JVM memory!

---

## 8. Checkpointing & Write-Ahead Logs (WAL)

If your laptop loses power while Spark is processing micro-batch #42:
- Spark maintains a **Checkpoint Directory** on disk:
  ```
  /checkpoints/
  |-- offsets/      <-- Exactly which Kafka offsets were read
  |-- commits/      <-- Which micro-batches completed successfully
  |-- state/        <-- RocksDB/HDFS state stores for windowed aggregations
  ```
- When restarted, Spark inspects the checkpoint, realizes Batch #42 did not commit, rewinds Kafka offsets to Batch #42, and reprocesses it without missing or duplicating a single record (**End-to-End Exactly-Once Semantics**).

---

## 9. How to Run PySpark on an 8GB Laptop

### The Memory Safeguard:
By default, Spark tries to claim multiple gigabytes of memory. Configure your local `SparkSession` with strict caps:

```python
from pyspark.sql import SparkSession

spark = SparkSession.builder \
    .appName("TEQ-Local-Streaming") \
    .master("local[2]") \
    .config("spark.driver.memory", "1g") \
    .config("spark.executor.memory", "1g") \
    .config("spark.sql.shuffle.partitions", "2") \
    .getOrCreate()
```
- `master("local[2]")`: Restricts Spark to 2 CPU worker threads.
- `driver.memory = "1g"`: Prevents Spark from starving Windows 11 of RAM.
- `shuffle.partitions = 2`: Default is 200, which creates 200 tiny overhead tasks on a laptop; setting it to 2 makes shuffles instantaneous.

---

## 10. Python Code: PySpark Structured Streaming Pipeline

Here is the production PySpark streaming pipeline reading from Kafka, parsing JSON schemas, calculating 30-second windowed traffic statistics, and writing to an output sink:

```python
# scripts/spark_streaming_pipeline.py
from pyspark.sql import SparkSession
from pyspark.sql.functions import from_json, col, window, avg, count
from pyspark.sql.types import StructType, StructField, StringType, DoubleType, TimestampType

# 1. Initialize Memory-Capped Local Spark Session
spark = SparkSession.builder \
    .appName("TEQ-Traffic-Aggregator") \
    .master("local[2]") \
    .config("spark.driver.memory", "1g") \
    .config("spark.sql.shuffle.partitions", "2") \
    .getOrCreate()

spark.sparkContext.setLogLevel("WARN")

# 2. Define Strict Schema for Kafka JSON Telemetry
telemetry_schema = StructType([
    StructField("sensor_id", StringType(), False),
    StructField("timestamp", TimestampType(), False),
    StructField("speed_kmh", DoubleType(), False),
    StructField("vehicle_count", DoubleType(), False),
    StructField("road_segment", StringType(), False)
])

# 3. Read Stream from Apache Kafka Broker
print("[*] Connecting PySpark Structured Stream to Kafka broker...")
raw_kafka_stream = spark.readStream \
    .format("kafka") \
    .option("kafka.bootstrap.servers", "localhost:9092") \
    .option("subscribe", "traffic-sensors") \
    .option("startingOffsets", "latest") \
    .load()

# 4. Parse Value Bytes into Typed DataFrame
parsed_stream = raw_kafka_stream \
    .selectExpr("CAST(value AS STRING) as json_payload") \
    .select(from_json(col("json_payload"), telemetry_schema).alias("data")) \
    .select("data.*")

# 5. Define 30-Second Micro-Batch Window with 10-Minute Watermarking
windowed_aggregations = parsed_stream \
    .withWatermark("timestamp", "10 minutes") \
    .groupBy(
        window(col("timestamp"), "30 seconds", "15 seconds"), # 30s window, slides every 15s
        col("road_segment")
    ) \
    .agg(
        avg("speed_kmh").alias("avg_speed"),
        count("vehicle_count").alias("total_vehicles")
    )

# 6. Output Results to Console Sink (or downstream emergency Kafka topic)
query = windowed_aggregations.writeStream \
    .outputMode("update") \
    .format("console") \
    .option("truncate", "false") \
    .trigger(processingTime="10 seconds") \
    .start()

print("[+] Stream active! Aggregating 30-second micro-batches...")
query.awaitTermination()
```

---

## 11. Viva / Interview Questions on Apache Spark

### Q1: "What is Apache Spark, and why is it faster than Hadoop MapReduce?"
> **Master Answer:**  
> "Apache Spark is an open-source, distributed general-purpose cluster-computing engine designed for large-scale data processing. It is significantly faster than Hadoop MapReduce (up to 100x in memory) because it performs **in-memory computing**. While MapReduce writes intermediate computation results to physical disk (HDFS) between every Map and Reduce stage, Spark retains intermediate datasets in RAM across iterations using Resilient Distributed Datasets (RDDs) and DataFrames, drastically reducing disk I/O bottlenecks."

### Q2: "What is an RDD, and what makes it resilient?"
> **Master Answer:**  
> "An RDD (Resilient Distributed Dataset) is an immutable, distributed collection of data records partitioned across cluster nodes. Its resilience is achieved through a **Lineage Graph (DAG - Directed Acyclic Graph)**: instead of replicating data across disks, Spark remembers the exact sequence of transformations used to build the RDD. If a worker node crashes and loses a partition, Spark uses the lineage graph to recompute only the missing partition from the original source without restarting the entire computation."

### Q3: "What is the difference between Spark's micro-batch model and Flink's continuous streaming?"
> **Master Answer:**  
> "Apache Flink operates on a continuous, event-driven streaming model where each event is processed individually by operators with sub-millisecond latencies. Apache Spark Structured Streaming uses a **Micro-Batch Execution Engine** (discretized streams) where incoming events over a short trigger duration (e.g., 500ms to 30s) are batched together and processed using Spark's vectorized SQL Catalyst Optimizer and Tungsten off-heap execution engine. While Flink offers lower latency, Spark's micro-batch architecture achieves vastly higher throughput, simpler state recovery via write-ahead checkpointing, and unified code execution between streaming and historical batch analytics."

### Q4: "What is a Watermark in Spark Structured Streaming, and why is it necessary?"
> **Master Answer:**  
> "In stateful stream processing with event-time windowing, Spark maintains aggregate states in an in-memory state store. If events arrive out-of-order or late due to network latency, Spark needs to know how long to wait before finalizing a window. A **Watermark** is a moving temporal threshold ($T_{max} - \Delta_{delay}$) that defines the maximum allowable lateness for incoming data. Once the watermark passes the end of a time window, Spark drops the state for that window from memory and discards any subsequent late records, bounding memory consumption and preventing JVM out-of-memory crashes."
