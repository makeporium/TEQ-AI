@echo off
TITLE TEQ CityPulse - Unified Launch Controller
COLOR 0B

echo ===============================================================================
echo                TEQ (THAT ESCALATED QUICKLY) - CITYPULSE
echo         Autonomous Urban Incident Detection & Emergency Dispatch System
echo ===============================================================================
echo.
echo [*] Checking host prerequisites...

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [!] ERROR: Python is not found in your PATH. Please install Python 3.10+
    pause
    exit /b 1
)

where npm >nul 2>nul
if %errorlevel% neq 0 (
    echo [!] ERROR: Node.js / NPM is not found in your PATH. Please install Node.js LTS
    pause
    exit /b 1
)

echo [+] Python and Node.js detected.
echo.
echo [*] Step 1/3: Starting FastAPI Backend on http://127.0.0.1:8000 ...
echo     (Loading 4 ML Models: Random Forest, XGBoost SMOTE, PyTorch LSTM, TF-IDF NLP)
echo     (Loading OpenStreetMap Graph: 6,792 Nodes, 18,349 Edges)
start "TEQ CityPulse - FastAPI Backend (Port 8000)" cmd /k "python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload"

echo [*] Waiting 5 seconds for ML Models and OSM Graph to initialize...
timeout /t 5 /nobreak >nul

echo.
echo [*] Step 2/3: Starting Vite Frontend on http://localhost:5173 ...
start "TEQ CityPulse - Vite Frontend (Port 5173)" cmd /k "npm run dev"

echo [*] Waiting 3 seconds for Vite dev server to bind port...
timeout /t 3 /nobreak >nul

echo.
echo [*] Step 3/3: Opening TEQ CityPulse Command Center in your default browser...
start http://localhost:5173/

echo.
echo ===============================================================================
echo [+] System successfully launched!
echo     - Frontend Dashboard:   http://localhost:5173/
echo     - Backend Swagger Docs: http://127.0.0.1:8000/docs
echo     - System Health Check:  http://127.0.0.1:8000/api/health
echo.
echo [*] Press any key to exit this launcher window (servers will remain active).
echo ===============================================================================
pause >nul
