@echo off
echo ╔════════════════════════════════════════╗
echo ║     KAIRA - Starting All Services     ║
echo ╚════════════════════════════════════════╝
echo.

:: Get the directory where this script is located
cd /d %~dp0

:: Check if virtual environment exists
if not exist "venv\Scripts\activate.bat" (
    echo ❌ Virtual environment not found!
    echo    Run setup_complete.ps1 first
    pause
    exit /b 1
)

echo [1/3] Starting Ollama service...
start "Ollama Service" /MIN cmd /c "ollama serve"
timeout /t 3 /nobreak >nul
echo ✅ Ollama running

echo.
echo [2/3] Starting KAIRA Backend Server...
echo    URL: http://localhost:8000
start "KAIRA Backend" cmd /k "cd /d %~dp0 && call venv\Scripts\activate.bat && python kaira_unified.py"
timeout /t 5 /nobreak >nul
echo ✅ Backend server starting...

echo.
echo [3/3] Starting KAIRA Voice Interface (Pygame)...
echo    Opening animated face window...
timeout /t 2 /nobreak >nul
start "KAIRA Voice Interface" cmd /k "cd /d %~dp0 && call venv\Scripts\activate.bat && python kaira_voice_simple.py"

echo.
echo ╔════════════════════════════════════════╗
echo ║     ✅ All Services Started! 🎉       ║
echo ╚════════════════════════════════════════╝
echo.
echo Running services:
echo   🔧 Ollama Service      (background)
echo   🌐 Backend API         (http://localhost:8000)
echo   🎨 Voice Interface     (Pygame window)
echo.
echo Press SPACE in the Pygame window to talk to KAIRA!
echo.
echo To stop all services, close all terminal windows.
echo.
pause
