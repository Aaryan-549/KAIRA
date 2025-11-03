# ==========================================
# KAIRA - Stop All Services
# Stops: Ollama + Backend + Voice Interface
# ==========================================

Write-Host "`n╔════════════════════════════════════════╗" -ForegroundColor Yellow
Write-Host "║     KAIRA - Stopping All Services     ║" -ForegroundColor Yellow
Write-Host "╚════════════════════════════════════════╝`n" -ForegroundColor Yellow

$stopped = 0

# Stop Python processes (kaira_unified.py and kaira_voice_simple.py)
Write-Host "[1/3] Stopping KAIRA Backend and Voice Interface..." -ForegroundColor Yellow

$pythonProcesses = Get-Process python -ErrorAction SilentlyContinue | Where-Object {
    $_.MainWindowTitle -match "kaira" -or 
    $_.CommandLine -match "kaira_unified" -or 
    $_.CommandLine -match "kaira_voice_simple"
}

if ($pythonProcesses) {
    $pythonProcesses | ForEach-Object {
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
        $stopped++
    }
    Write-Host "✅ Python processes stopped ($stopped found)" -ForegroundColor Green
} else {
    Write-Host "⚠️  No KAIRA Python processes found" -ForegroundColor Gray
}

# Stop Ollama service
Write-Host "`n[2/3] Stopping Ollama service..." -ForegroundColor Yellow

$ollamaProcesses = Get-Process ollama -ErrorAction SilentlyContinue
if ($ollamaProcesses) {
    $ollamaProcesses | Stop-Process -Force -ErrorAction SilentlyContinue
    Write-Host "✅ Ollama service stopped" -ForegroundColor Green
    $stopped++
} else {
    Write-Host "⚠️  Ollama not running" -ForegroundColor Gray
}

# Close PowerShell windows running KAIRA
Write-Host "`n[3/3] Closing KAIRA terminal windows..." -ForegroundColor Yellow

$currentPID = $PID
Get-Process powershell -ErrorAction SilentlyContinue | Where-Object {
    $_.Id -ne $currentPID -and 
    $_.MainWindowTitle -match "KAIRA"
} | ForEach-Object {
    Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
    $stopped++
}

Write-Host "✅ Terminal windows closed" -ForegroundColor Green

# Summary
Write-Host "`n╔════════════════════════════════════════╗" -ForegroundColor Green
Write-Host "║     ✅ All Services Stopped! 🛑       ║" -ForegroundColor Green
Write-Host "╚════════════════════════════════════════╝`n" -ForegroundColor Green

if ($stopped -gt 0) {
    Write-Host "Stopped $stopped process(es)" -ForegroundColor White
} else {
    Write-Host "No KAIRA services were running" -ForegroundColor Gray
}

Write-Host "`nTo start again, run: .\start_all.ps1" -ForegroundColor Cyan
Write-Host ""

Start-Sleep -Seconds 2
