#!/usr/bin/env pwsh
# KAIRA Setup Script for Windows (PowerShell)
# This script sets up the optimized KAIRA environment

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "   KAIRA v2.0 Setup Script" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check Python version
Write-Host "Checking Python version..." -ForegroundColor Yellow
$pythonVersion = python --version 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "  ✓ $pythonVersion" -ForegroundColor Green
} else {
    Write-Host "  ✗ Python not found! Please install Python 3.8+" -ForegroundColor Red
    exit 1
}

# Create virtual environment
Write-Host ""
Write-Host "Creating virtual environment..." -ForegroundColor Yellow
if (Test-Path "kaira_env") {
    Write-Host "  ⚠ Virtual environment already exists" -ForegroundColor Yellow
    $response = Read-Host "  Do you want to recreate it? (y/N)"
    if ($response -eq "y" -or $response -eq "Y") {
        Remove-Item -Recurse -Force kaira_env
        python -m venv kaira_env
        Write-Host "  ✓ Virtual environment recreated" -ForegroundColor Green
    }
} else {
    python -m venv kaira_env
    Write-Host "  ✓ Virtual environment created" -ForegroundColor Green
}

# Activate virtual environment
Write-Host ""
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& .\kaira_env\Scripts\Activate.ps1

# Upgrade pip
Write-Host ""
Write-Host "Upgrading pip..." -ForegroundColor Yellow
python -m pip install --upgrade pip | Out-Null
Write-Host "  ✓ pip upgraded" -ForegroundColor Green

# Install requirements
Write-Host ""
Write-Host "Installing optimized dependencies..." -ForegroundColor Yellow
Write-Host "  (This may take a few minutes)" -ForegroundColor Gray
pip install -r requirements_optimized.txt
if ($LASTEXITCODE -eq 0) {
    Write-Host "  ✓ Dependencies installed" -ForegroundColor Green
} else {
    Write-Host "  ✗ Failed to install dependencies" -ForegroundColor Red
    exit 1
}

# Choose LLM backend
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Choose LLM Backend:" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "1) Groq API (fastest, requires API key)" -ForegroundColor White
Write-Host "2) Local Llama via Ollama (private, no internet)" -ForegroundColor White
Write-Host "3) Google Gemini (fallback, existing setup)" -ForegroundColor White
Write-Host ""
$llmChoice = Read-Host "Enter choice (1, 2, or 3)"

# Create .env file
Write-Host ""
Write-Host "Creating .env configuration..." -ForegroundColor Yellow

if (Test-Path ".env") {
    Write-Host "  ⚠ .env file already exists" -ForegroundColor Yellow
    $response = Read-Host "  Do you want to overwrite it? (y/N)"
    if ($response -ne "y" -and $response -ne "Y") {
        Write-Host "  Keeping existing .env" -ForegroundColor Gray
        $llmChoice = "0"  # Skip env creation
    }
}

if ($llmChoice -eq "1") {
    # Groq API
    Write-Host "  Selected: Groq API" -ForegroundColor Green
    $groqKey = Read-Host "  Enter your Groq API key (get from https://console.groq.com/keys)"
    
    @"
USE_LOCAL_LLM=false
GROQ_API_KEY=$groqKey
GOOGLE_API_KEY=
WHISPER_MODEL=base
ENABLE_CACHING=true
SERVICE_PORT=8000
DEBUG=true
"@ | Out-File -FilePath .env -Encoding utf8
    
    Write-Host "  ✓ .env configured for Groq API" -ForegroundColor Green

} elseif ($llmChoice -eq "2") {
    # Local Ollama
    Write-Host "  Selected: Local Ollama" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Installing Ollama..." -ForegroundColor Yellow
    Write-Host "  ⚠ Please download and install Ollama from:" -ForegroundColor Yellow
    Write-Host "    https://ollama.com/download/windows" -ForegroundColor Cyan
    Write-Host ""
    $response = Read-Host "  Have you installed Ollama? (y/N)"
    
    if ($response -eq "y" -or $response -eq "Y") {
        Write-Host "  Pulling Llama 3.2 model..." -ForegroundColor Yellow
        ollama pull llama3.2
        
        @"
USE_LOCAL_LLM=true
GROQ_API_KEY=
GOOGLE_API_KEY=
WHISPER_MODEL=base
ENABLE_CACHING=true
SERVICE_PORT=8000
DEBUG=true
"@ | Out-File -FilePath .env -Encoding utf8
        
        Write-Host "  ✓ .env configured for local Ollama" -ForegroundColor Green
    } else {
        Write-Host "  ⚠ Please install Ollama and run this script again" -ForegroundColor Yellow
    }

} elseif ($llmChoice -eq "3") {
    # Gemini API
    Write-Host "  Selected: Google Gemini" -ForegroundColor Green
    $geminiKey = Read-Host "  Enter your Google API key (or press Enter to skip)"
    
    @"
USE_LOCAL_LLM=false
GROQ_API_KEY=
GOOGLE_API_KEY=$geminiKey
WHISPER_MODEL=base
ENABLE_CACHING=true
SERVICE_PORT=8000
DEBUG=true
"@ | Out-File -FilePath .env -Encoding utf8
    
    Write-Host "  ✓ .env configured for Gemini API" -ForegroundColor Green
}

# Convert embeddings to ChromaDB
Write-Host ""
Write-Host "Setting up knowledge base..." -ForegroundColor Yellow
if (Test-Path "RAG/embeddings.npy" -and Test-Path "RAG/chunks.npy") {
    if (-not (Test-Path "chroma_db")) {
        Write-Host "  Converting embeddings to ChromaDB..." -ForegroundColor Gray
        python -c @"
import chromadb
import numpy as np

try:
    embeddings = np.load('RAG/embeddings.npy')
    chunks = np.load('RAG/chunks.npy', allow_pickle=True)
    
    client = chromadb.PersistentClient(path='./chroma_db')
    collection = client.create_collection('kaira_knowledge')
    
    batch_size = 100
    for i in range(0, len(chunks), batch_size):
        end_idx = min(i + batch_size, len(chunks))
        collection.add(
            documents=chunks[i:end_idx].tolist(),
            embeddings=embeddings[i:end_idx].tolist(),
            ids=[f'chunk_{j}' for j in range(i, end_idx)]
        )
    
    print(f'  ✓ Created ChromaDB with {len(chunks)} chunks')
except Exception as e:
    print(f'  ⚠ Failed to create ChromaDB: {e}')
"@
    } else {
        Write-Host "  ✓ ChromaDB already exists" -ForegroundColor Green
    }
} else {
    Write-Host "  ⚠ RAG embeddings not found (RAG/embeddings.npy)" -ForegroundColor Yellow
    Write-Host "    Run embedding_script.py to create them" -ForegroundColor Gray
}

# Summary
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "   Setup Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host ""
Write-Host "1. Review your .env file if needed" -ForegroundColor White
Write-Host "2. Start KAIRA unified service:" -ForegroundColor White
Write-Host "   python kaira_unified.py" -ForegroundColor Cyan
Write-Host ""
Write-Host "3. In another terminal, start the face:" -ForegroundColor White
Write-Host "   python speaking_face_v2.py" -ForegroundColor Cyan
Write-Host ""
Write-Host "Quick test:" -ForegroundColor Yellow
Write-Host "   Open http://localhost:8000 in your browser" -ForegroundColor Cyan
Write-Host ""
Write-Host "For more details, see MIGRATION.md" -ForegroundColor Gray
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
