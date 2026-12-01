@echo off
TITLE TEQ CityPulse - Full Big Data Launch Controller (Kafka + Spark + FastAPI + React)
COLOR 0B

echo ===============================================================================
echo                TEQ (THAT ESCALATED QUICKLY) - CITYPULSE
echo   Apache Kafka KRaft + PySpark Streaming + FastAPI + YOLOv8 + React Dashboard
echo ===============================================================================
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [!] ERROR: Python not found in PATH.
    pause
    exit /b 1
)

where npm >nul 2>nul
if %errorlevel% neq 0 (
    echo [!] ERROR: Node.js / npm not found in PATH.
    pause
    exit /b 1
)

set "JAVA_HOME=C:\Program Files\Java\jdk-24"
set "PATH=%JAVA_HOME%\bin;%PATH%"
set "KAFKA_HEAP_OPTS=-Xmx512M -Xms512M"

if exist "tools\kafka\libs" (
    echo [*] Step 1/4: Formatting ^& Starting Apache Kafka KRaft Broker (Port 9092^)...
    python kafka\run_local_kafka.py --format-only
    start "TEQ CityPulse - Apache Kafka KRaft (9092)" cmd /k "set JAVA_HOME=C:\Program Files\Java\jdk-24&& python kafka\run_local_kafka.py"
    echo [*] Waiting 6 seconds for Kafka broker to bind 9092...
    timeout /t 6 /nobreak >nul
) else (
    echo [!] tools\kafka not found - starting FastAPI in replay mode.
)

if exist "spark\streaming_feature_join.py" (
    echo [*] Step 2/4: Starting PySpark 4.3 Structured Streaming (4-Topic Spatial Join^)...
    start "TEQ CityPulse - PySpark Streaming" cmd /k "set JAVA_HOME=C:\Program Files\Java\jdk-24&& python spark\streaming_feature_join.py"
    timeout /t 4 /nobreak >nul
)

echo [*] Step 3/4: Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "TEQ CityPulse - FastAPI Backend (8000)" cmd /k "set JAVA_HOME=C:\Program Files\Java\jdk-24&& set KAFKA_ENABLED=true&& set SPARK_ENABLED=true&& python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000"

echo [*] Waiting for FastAPI backend on http://127.0.0.1:8000/api/health ...
powershell -NoProfile -Command "for ($i=0; $i -lt 30; $i++) { try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://127.0.0.1:8000/api/health; if ($r.StatusCode -eq 200) { break } } catch {}; Start-Sleep -Seconds 1 }"

echo [*] Step 4/4: Starting Vite Frontend on http://localhost:5173 ...
start "TEQ CityPulse - Vite Frontend (5173)" cmd /k "npm run dev"
timeout /t 3 /nobreak >nul

start http://localhost:5173/

echo.
echo ===============================================================================
echo [+] Full stack launched!
echo     - Dashboard & Video AI: http://localhost:5173/
echo     - Backend API & Health: http://127.0.0.1:8000/api/health
echo     - Apache Kafka Broker:  localhost:9092 (KRaft)
echo ===============================================================================
pause >nul
