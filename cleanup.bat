@echo off
REM ============================================================
REM  KAIRA - Cleanup Script
REM  Stops all Python processes and Node servers
REM ============================================================

echo.
echo ============================================================
echo   KAIRA CLEANUP - Stopping All Services
echo ============================================================
echo.

echo Stopping all Python processes...
taskkill /F /IM python.exe /T 2>nul

echo Stopping all Node.js processes...
taskkill /F /IM node.exe /T 2>nul

echo.
echo ============================================================
echo   All services stopped!
echo ============================================================
echo.

pause
