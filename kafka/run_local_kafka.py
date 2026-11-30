"""Native Windows launcher for Apache Kafka 4.1.2 (KRaft mode).

Bypasses tools/kafka/bin/windows/kafka-run-class.bat, whose per-JAR env var
concatenation exceeds Windows cmd.exe's 8191-character limit on deep paths.
Instead, invokes java.exe directly with JVM wildcard classpath expansion (-cp libs/*).
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
KAFKA_HOME = BASE_DIR / "tools" / "kafka"
KAFKA_LIBS = KAFKA_HOME / "libs"
PROPS_PATH = BASE_DIR / "kafka" / "kraft-local.properties"
KRAFT_LOG_DIR = BASE_DIR / "data" / "kafka-kraft-logs"
KAFKA_SYS_LOGS = BASE_DIR / "data" / "kafka-logs"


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


def main() -> int:
    parser = argparse.ArgumentParser(description="Start local Apache Kafka 4.1.2 KRaft broker.")
    parser.add_argument(
        "--format-only",
        action="store_true",
        help="Format KRaft log directory if needed and exit without starting the broker.",
    )
    args = parser.parse_args()

    if not KAFKA_LIBS.exists():
        print(f"[Kafka] ERROR: Kafka libs directory not found at {KAFKA_LIBS}", file=sys.stderr)
        return 1
    if not PROPS_PATH.exists():
        print(f"[Kafka] ERROR: Properties file not found at {PROPS_PATH}", file=sys.stderr)
        return 1

    java_exe = find_java_exe()
    ensure_kraft_formatted(java_exe)
    if args.format_only:
        print("[Kafka] KRaft storage format verified.", flush=True)
        return 0

    print(f"[Kafka] Starting Apache Kafka 4.1.2 KRaft broker using {java_exe}...", flush=True)
    server_cmd = build_base_jvm_cmd(
        java_exe, "log4j2.yaml", ["-Xmx512M", "-Xms512M"]
    ) + ["kafka.Kafka", str(PROPS_PATH)]

    proc = subprocess.Popen(server_cmd, cwd=str(BASE_DIR))
    try:
        return proc.wait()
    except KeyboardInterrupt:
        print("\n[Kafka] Shutting down broker...", flush=True)
        proc.terminate()
        try:
            return proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
