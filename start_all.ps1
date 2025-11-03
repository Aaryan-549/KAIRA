# ==========================================
# KAIRA - Start All Services (PowerShell)
# Starts: Ollama + Backend + Voice Interface
# ==========================================

Write-Host "`n╔════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║     KAIRA - Starting All Services     ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════╝`n" -ForegroundColor Cyan

# Check if virtual environment exists
if (-not (Test-Path "venv\Scripts\Activate.ps1")) {
    Write-Host "❌ Virtual environment not found!" -ForegroundColor Red
    Write-Host "   Run setup_complete.ps1 first" -ForegroundColor Yellow
    pause
    exit 1
}

# ==========================================
# Step 1: Start Ollama Service
# ==========================================
Write-Host "[1/3] Starting Ollama service..." -ForegroundColor Yellow

$ollamaRunning = Get-Process ollama -ErrorAction SilentlyContinue
if ($ollamaRunning) {
    Write-Host "✅ Ollama already running" -ForegroundColor Green
} else {
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 3
    Write-Host "✅ Ollama service started" -ForegroundColor Green
}

# ==========================================
# Step 2: Start Backend Server
# ==========================================
Write-Host "`n[2/3] Starting KAIRA Backend Server..." -ForegroundColor Yellow
Write-Host "   URL: http://localhost:8000" -ForegroundColor Gray

$backendScript = @"
cd '$PWD'
.\venv\Scripts\Activate.ps1
Write-Host '🌐 KAIRA Backend Server' -ForegroundColor Cyan
Write-Host '========================' -ForegroundColor Cyan
python kaira_unified.py
"@

Start-Process powershell -ArgumentList "-NoExit", "-Command", $backendScript

Start-Sleep -Seconds 5
Write-Host "✅ Backend server starting..." -ForegroundColor Green

# ==========================================
# Step 3: Start Voice Interface (Pygame)
# ==========================================
Write-Host "`n[3/3] Starting KAIRA Voice Interface..." -ForegroundColor Yellow
Write-Host "   Opening animated face window..." -ForegroundColor Gray

$voiceScript = @"
cd '$PWD'
.\venv\Scripts\Activate.ps1
Write-Host '🎨 KAIRA Voice Interface' -ForegroundColor Cyan
Write-Host '========================' -ForegroundColor Cyan
python kaira_voice_simple.py
"@

Start-Process powershell -ArgumentList "-NoExit", "-Command", $voiceScript

Start-Sleep -Seconds 2

# ==========================================
# All Services Started
# ==========================================
Write-Host "`n╔════════════════════════════════════════╗" -ForegroundColor Green
Write-Host "║     ✅ All Services Started! 🎉       ║" -ForegroundColor Green
Write-Host "╚════════════════════════════════════════╝`n" -ForegroundColor Green

Write-Host "Running Services:" -ForegroundColor White
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray
Write-Host "  🔧 Ollama Service      (background)" -ForegroundColor Cyan
Write-Host "  🌐 Backend API         (http://localhost:8000)" -ForegroundColor Cyan
Write-Host "  🎨 Voice Interface     (Pygame window)" -ForegroundColor Cyan

Write-Host "`nHow to Use:" -ForegroundColor White
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray
Write-Host "  1. Wait for Pygame window to appear" -ForegroundColor Gray
Write-Host "  2. Press SPACE BAR to start talking" -ForegroundColor Gray
Write-Host "  3. Speak your question" -ForegroundColor Gray
Write-Host "  4. KAIRA will respond with voice!" -ForegroundColor Gray

Write-Host "`nTo Stop All Services:" -ForegroundColor White
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray
Write-Host "  - Close all PowerShell windows" -ForegroundColor Gray
Write-Host "  - Or run: .\stop_all.ps1" -ForegroundColor Gray

Write-Host "`n╔════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║  Ready to chat with KAIRA! 🤖         ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════╝`n" -ForegroundColor Cyan

Write-Host "Press any key to close this window (services will continue running)..." -ForegroundColor DarkGray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
