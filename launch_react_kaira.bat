@echo off
REM ============================================================
REM  KAIRA React Frontend - Complete System Launcher
REM ============================================================

echo.
echo ============================================================
echo   KAIRA REACT FRONTEND LAUNCHER
echo ============================================================
echo.
echo This will start all KAIRA services and the React frontend.
echo Press Ctrl+C in any window to stop that service.
echo.
echo Services to be launched:
echo   1. Camera Server (Port 8080)
echo   2. Camera Receiver
echo   3. Face Recognition Service
echo   4. Live API (Port 8081)
echo   5. KAIRA Core (Headless Mode)
echo   6. WebSocket Bridge (Port 8082)
echo   7. React Frontend (Port 5173)
echo.
echo ============================================================
echo.

pause

REM Get the directory where the batch file is located
cd /d "%~dp0"

echo Starting services...
echo.

REM 1. Camera Server
echo [1/7] Starting Camera Server...
start "KAIRA - Camera Server" cmd /k "python serve_camera.py"
timeout /t 2 /nobreak >nul

REM 2. Camera Receiver
echo [2/7] Starting Camera Receiver...
start "KAIRA - Camera Receiver" cmd /k "python camera_recv.py"
timeout /t 2 /nobreak >nul

REM 3. Face Recognition Service
echo [3/7] Starting Face Recognition Service...
start "KAIRA - Face Recognition" cmd /k "python face_recognition_service.py"
timeout /t 2 /nobreak >nul

REM 4. Live API
echo [4/7] Starting Live API...
start "KAIRA - Live API" cmd /k "python liveapi.py"
timeout /t 3 /nobreak >nul

REM 5. KAIRA Core (Headless)
echo [5/7] Starting KAIRA Core (Headless Mode)...
start "KAIRA - Core (Headless)" cmd /k "python main_headless.py"
timeout /t 2 /nobreak >nul

REM 6. WebSocket Bridge
echo [6/7] Starting WebSocket Bridge...
start "KAIRA - WebSocket Bridge" cmd /k "python websocket_bridge.py"
timeout /t 2 /nobreak >nul

REM 7. React Frontend
echo [7/7] Starting React Frontend...
start "KAIRA - React Frontend" cmd /k "cd robo-face-component && npm run dev"
timeout /t 3 /nobreak >nul

echo.
echo ============================================================
echo   ALL SERVICES STARTED!
echo ============================================================
echo.
echo React Frontend will be available at:
echo   http://localhost:5173
echo.
echo The browser should open automatically in a few seconds.
echo If not, please open the URL manually.
echo.
echo To stop all services:
echo   - Close all the terminal windows
echo   - Or run cleanup.bat
echo.
echo ============================================================
echo.

REM Wait a bit for the React server to start, then open browser
timeout /t 5 /nobreak >nul
start http://localhost:5173

echo.
echo You can now close this window.
echo The services will continue running in their own windows.
echo.
pause
