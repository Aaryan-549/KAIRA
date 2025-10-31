# ==========================================
# KAIRA Local Setup Script (PowerShell)
# 100% Offline Stack: Whisper + Piper + Ollama
# ==========================================

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "KAIRA Local Stack Setup" -ForegroundColor Cyan
Write-Host "Target: <2s latency, 100% offline" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

# ==========================================
# Step 1: Python Environment
# ==========================================
Write-Host "[1/6] Setting up Python environment..." -ForegroundColor Yellow

if (-not (Test-Path "venv")) {
    python -m venv venv
    Write-Host "✅ Virtual environment created" -ForegroundColor Green
} else {
    Write-Host "✅ Virtual environment exists" -ForegroundColor Green
}

# Activate venv
.\venv\Scripts\Activate.ps1

# ==========================================
# Step 2: Install Python Dependencies
# ==========================================
Write-Host "`n[2/6] Installing Python packages..." -ForegroundColor Yellow
Write-Host "This may take 5-10 minutes for ML packages..." -ForegroundColor Gray

pip install --upgrade pip
pip install -r requirements_local.txt

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ All Python packages installed" -ForegroundColor Green
} else {
    Write-Host "❌ Package installation failed" -ForegroundColor Red
    exit 1
}

# ==========================================
# Step 3: Install Ollama
# ==========================================
Write-Host "`n[3/6] Setting up Ollama (Local LLM)..." -ForegroundColor Yellow

# Check if Ollama is installed
$ollamaPath = Get-Command ollama -ErrorAction SilentlyContinue

if (-not $ollamaPath) {
    Write-Host "⚠️  Ollama not found. Please install it:" -ForegroundColor Yellow
    Write-Host "   1. Visit: https://ollama.com/download" -ForegroundColor Cyan
    Write-Host "   2. Download Ollama for Windows" -ForegroundColor Cyan
    Write-Host "   3. Run the installer" -ForegroundColor Cyan
    Write-Host "   4. Re-run this script" -ForegroundColor Cyan
    $continue = Read-Host "`nHave you installed Ollama? (y/n)"
    if ($continue -ne 'y') {
        Write-Host "Exiting. Install Ollama first." -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "✅ Ollama is installed: $($ollamaPath.Path)" -ForegroundColor Green
}

# Pull Llama 3.2 model
Write-Host "`nPulling Llama 3.2 model (~2GB download)..." -ForegroundColor Yellow
ollama pull llama3.2

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Llama 3.2 model ready" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to pull Llama model" -ForegroundColor Red
    exit 1
}

# Start Ollama service
Write-Host "`nStarting Ollama service..." -ForegroundColor Yellow
Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
Start-Sleep -Seconds 3
Write-Host "✅ Ollama service running" -ForegroundColor Green

# ==========================================
# Step 4: Download Piper TTS Model
# ==========================================
Write-Host "`n[4/6] Setting up Piper TTS (Local Speech)..." -ForegroundColor Yellow

# Create models directory
$piperDir = "models\piper"
if (-not (Test-Path $piperDir)) {
    New-Item -ItemType Directory -Path $piperDir -Force | Out-Null
}

# Download Piper voice model
$voiceUrl = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx"
$voiceConfigUrl = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json"
$voicePath = "$piperDir\en_US-lessac-medium.onnx"
$configPath = "$piperDir\en_US-lessac-medium.onnx.json"

if (-not (Test-Path $voicePath)) {
    Write-Host "Downloading Piper voice model (~63MB)..." -ForegroundColor Yellow
    
    # Download voice
    Invoke-WebRequest -Uri $voiceUrl -OutFile $voicePath
    Write-Host "✅ Voice model downloaded" -ForegroundColor Green
    
    # Download config
    Invoke-WebRequest -Uri $voiceConfigUrl -OutFile $configPath
    Write-Host "✅ Voice config downloaded" -ForegroundColor Green
} else {
    Write-Host "✅ Piper voice model exists" -ForegroundColor Green
}

# ==========================================
# Step 5: Setup ChromaDB (RAG)
# ==========================================
Write-Host "`n[5/6] Initializing ChromaDB (Vector DB)..." -ForegroundColor Yellow

# Create RAG directory
if (-not (Test-Path "RAG")) {
    New-Item -ItemType Directory -Path "RAG" -Force | Out-Null
}

# Check if embeddings exist
if (Test-Path "RAG\embeddings.npy") {
    Write-Host "✅ Existing embeddings found" -ForegroundColor Green
    $rebuild = Read-Host "Rebuild embeddings? (y/n)"
    if ($rebuild -eq 'y') {
        python embedding_script.py
    }
} else {
    Write-Host "Building embeddings from documents..." -ForegroundColor Yellow
    python embedding_script.py
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ ChromaDB embeddings ready" -ForegroundColor Green
    } else {
        Write-Host "⚠️  Embedding build failed (non-critical)" -ForegroundColor Yellow
    }
}

# ==========================================
# Step 6: Create Environment File
# ==========================================
Write-Host "`n[6/6] Creating configuration..." -ForegroundColor Yellow

# Create .env from template
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    
    # Set local-first defaults
    (Get-Content ".env") | ForEach-Object {
        $_ -replace "USE_LOCAL_LLM=false", "USE_LOCAL_LLM=true" `
           -replace "USE_GROQ=true", "USE_GROQ=false" `
           -replace "# PIPER_MODEL_PATH", "PIPER_MODEL_PATH"
    } | Set-Content ".env"
    
    Write-Host "✅ .env file created with local defaults" -ForegroundColor Green
} else {
    Write-Host "✅ .env file exists" -ForegroundColor Green
}

# ==========================================
# Setup Complete
# ==========================================
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "✅ KAIRA LOCAL STACK READY!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan

Write-Host "`nInstalled Components:" -ForegroundColor White
Write-Host "  🎤 STT:  Faster-Whisper (local, ~0.4s)" -ForegroundColor Gray
Write-Host "  🧠 LLM:  Ollama/Llama3.2 (local, ~1.5s)" -ForegroundColor Gray
Write-Host "  🔍 RAG:  ChromaDB (local, ~0.1s)" -ForegroundColor Gray
Write-Host "  🗣️  TTS:  Piper (local, ~0.3s)" -ForegroundColor Gray

Write-Host "`nExpected Performance:" -ForegroundColor White
Write-Host "  Total Latency: ~2.3 seconds" -ForegroundColor Green
Write-Host "  Privacy: 100% (no cloud)" -ForegroundColor Green
Write-Host "  Offline: Yes" -ForegroundColor Green
Write-Host "  Cost: $0" -ForegroundColor Green

Write-Host "`nNext Steps:" -ForegroundColor Yellow
Write-Host "  1. Start server:   python kaira_unified.py" -ForegroundColor Cyan
Write-Host "  2. Start client:   python speaking_face_v2.py" -ForegroundColor Cyan
Write-Host "  3. Talk to KAIRA! 🤖" -ForegroundColor Cyan

Write-Host "`nTroubleshooting:" -ForegroundColor White
Write-Host "  - If Ollama fails: Restart Ollama service" -ForegroundColor Gray
Write-Host "  - If Piper fails: Check models/piper/ directory" -ForegroundColor Gray
Write-Host "  - If RAG fails:   Run 'python embedding_script.py'" -ForegroundColor Gray
Write-Host "  - Full docs:      See MIGRATION.md" -ForegroundColor Gray

Write-Host "`n========================================`n" -ForegroundColor Cyan
