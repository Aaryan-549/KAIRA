# KAIRA Startup Script
# Run this from D:\satrobo\KAIRA---Testing-Module

Write-Host "`n🚀 Starting KAIRA Unified Service..." -ForegroundColor Cyan
Write-Host "=" * 70 -ForegroundColor Gray

# Ensure we're in the right directory
$projectPath = "D:\satrobo\KAIRA---Testing-Module"
Set-Location $projectPath
Write-Host "📁 Working directory: $projectPath" -ForegroundColor Gray

# Activate venv if it exists
if (Test-Path ".\venv\Scripts\Activate.ps1") {
    Write-Host "🐍 Activating virtual environment..." -ForegroundColor Yellow
    & .\venv\Scripts\Activate.ps1
} else {
    Write-Host "⚠️  No virtual environment found" -ForegroundColor Yellow
}

Write-Host "`n" -ForegroundColor Gray
Write-Host "=" * 70 -ForegroundColor Gray

# Start KAIRA
python kaira_unified.py
