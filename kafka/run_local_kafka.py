"""Native Windows launcher for Apache Kafka 4.1.2 (KRaft mode).

Bypasses tools/kafka/bin/windows/kafka-run-class.bat, whose per-JAR env var
concatenation exceeds Windows cmd.exe's 8191-character limit on deep paths.
Instead, invokes java.exe directly with JVM wildcard classpath expansion (-cp libs/*).
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
KAFKA_HOME = BASE_DIR / "tools" / "kafka"
KAFKA_LIBS = KAFKA_HOME / "libs"
PROPS_PATH = BASE_DIR / "kafka" / "kraft-local.properties"
KRAFT_LOG_DIR = BASE_DIR / "data" / "kafka-kraft-logs"
KAFKA_SYS_LOGS = BASE_DIR / "data" / "kafka-logs"
SPARK_CHECKPOINT_DIR = BASE_DIR / "data" / "spark_checkpoints" / "fused_events_v2"


def find_java_exe() -> str:
    """Locate a working java.exe, preferring configured JAVA_HOME then JDK 24."""
    candidates = []
    env_java_home = os.getenv("JAVA_HOME", "").strip()
    if env_java_home:
        candidates.append(Path(env_java_home) / "bin" / "java.exe")
    candidates.extend([
        Path(r"C:\Program Files\Java\jdk-24\bin\java.exe"),
        Path(r"C:\Program Files\Java\jdk-21\bin\java.exe"),
        Path(r"C:\Program Files\Eclipse Adoptium\jdk-21\bin\java.exe"),
    ])
    for cand in candidates:
        if cand.exists():
            return str(cand)
    return "java"


def build_base_jvm_cmd(java_exe: str, log4j_filename: str, heap_opts: list[str]) -> list[str]:
    """Construct JVM command using wildcard classpath without long cmd lines."""
    KAFKA_SYS_LOGS.mkdir(parents=True, exist_ok=True)
    log4j_path = KAFKA_HOME / "config" / log4j_filename
    cmd = [
        java_exe,
        *heap_opts,
        "-server",
        "-XX:+UseG1GC",
        "-XX:MaxGCPauseMillis=20",
        "-XX:InitiatingHeapOccupancyPercent=35",
        "-XX:+ExplicitGCInvokesConcurrent",
        "-Djava.awt.headless=true",
        f"-Dkafka.logs.dir={KAFKA_SYS_LOGS}",
    ]
    if log4j_path.exists():
        cmd.append(f"-Dlog4j2.configurationFile={log4j_path.as_uri()}")
    cmd.extend(["-cp", str(KAFKA_LIBS / "*")])
    return cmd


def ensure_kraft_formatted(java_exe: str) -> None:
    """Format standalone KRaft log directory once if meta.properties is missing."""
    KRAFT_LOG_DIR.mkdir(parents=True, exist_ok=True)
    meta_file = KRAFT_LOG_DIR / "meta.properties"
    if meta_file.exists():
        return

    print("[Kafka] Formatting KRaft storage directory (first-time setup)...", flush=True)
    uuid_cmd = build_base_jvm_cmd(java_exe, "tools-log4j2.yaml", ["-Xmx256M"]) + [
        "kafka.tools.StorageTool",
        "random-uuid",
    ]
    uuid_res = subprocess.run(uuid_cmd, capture_output=True, text=True, check=True)
    cluster_id = uuid_res.stdout.strip().splitlines()[-1].strip()
    print(f"[Kafka] Generated KRaft cluster UUID: {cluster_id}", flush=True)

    fmt_cmd = build_base_jvm_cmd(java_exe, "tools-log4j2.yaml", ["-Xmx256M"]) + [
        "kafka.tools.StorageTool",
        "format",
        "--standalone",
        "-t",
        cluster_id,
        "-c",
        str(PROPS_PATH),
    ]
    subprocess.run(fmt_cmd, check=True)


def _handle_remove_readonly(func, path, _exc_info) -> None:
    """Clear Windows read-only bits before retrying rmtree removal."""
    try:
        os.chmod(path, 0o700)
        func(path)
    except OSError:
        pass


def reset_kraft_and_spark_state() -> None:
    """Clear KRaft metadata logs and dependent Spark offsets before reformatting."""
    import time
    for target in (KRAFT_LOG_DIR, SPARK_CHECKPOINT_DIR):
        if not target.exists():
            continue
        print(f"[Kafka] Clearing stale directory: {target}", flush=True)
        for _ in range(5):
            shutil.rmtree(target, onerror=_handle_remove_readonly)
            if not target.exists():
                break
            time.sleep(0.6)
        if target.exists():
            raise RuntimeError(f"Could not delete locked directory: {target}")


def run_broker_once(server_cmd: list[str]) -> tuple[int, bool]:
    """Start Kafka once and return (exit_code, saw_corrupt_record)."""
    saw_corrupt_record = False
    proc = subprocess.Popen(
        server_cmd,
        cwd=str(BASE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            if (
                "CorruptRecordException" in line
                or "InvalidRecordException" in line
                or "Found invalid offset during recovery" in line
                or "OffsetIndex.mmap" in line
                or "KafkaStorageException" in line
            ):
                saw_corrupt_record = True
        return proc.wait(), saw_corrupt_record
    except KeyboardInterrupt:
        print("\n[Kafka] Shutting down broker...", flush=True)
        proc.terminate()
        try:
            return proc.wait(timeout=10), saw_corrupt_record
        except subprocess.TimeoutExpired:
            proc.kill()
            return 1, saw_corrupt_record


def main() -> int:
    parser = argparse.ArgumentParser(description="Start local Apache Kafka 4.1.2 KRaft broker.")
    parser.add_argument(
        "--format-only",
        action="store_true",
        help="Format KRaft log directory if needed and exit without starting the broker.",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Wipe existing KRaft logs and Spark checkpoints, then reformat cleanly.",
    )
    args = parser.parse_args()

    if not KAFKA_LIBS.exists():
        print(f"[Kafka] ERROR: Kafka libs directory not found at {KAFKA_LIBS}", file=sys.stderr)
        return 1
    if not PROPS_PATH.exists():
        print(f"[Kafka] ERROR: Properties file not found at {PROPS_PATH}", file=sys.stderr)
        return 1

    java_exe = find_java_exe()
    if args.reset:
        reset_kraft_and_spark_state()
    ensure_kraft_formatted(java_exe)
    if args.format_only:
        print("[Kafka] KRaft storage format verified.", flush=True)
        return 0

    server_cmd = build_base_jvm_cmd(
        java_exe, "log4j2.yaml", ["-Xmx512M", "-Xms512M"]
    ) + ["kafka.Kafka", str(PROPS_PATH)]

    for attempt in range(2):
        print(f"[Kafka] Starting Apache Kafka 4.1.2 KRaft broker using {java_exe}...", flush=True)
        exit_code, saw_corrupt_record = run_broker_once(server_cmd)
        if exit_code == 0 or not saw_corrupt_record or attempt == 1:
            return exit_code
        print(
            "[Kafka] Detected CorruptRecordException in KRaft log; resetting storage and restarting once...",
            flush=True,
        )
        reset_kraft_and_spark_state()
        ensure_kraft_formatted(java_exe)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
