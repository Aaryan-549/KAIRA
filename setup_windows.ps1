# One-time setup on Windows. Run in PowerShell from this folder:
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Installing uv..."
    irm https://astral.sh/uv/install.ps1 | iex
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}

Write-Host "Installing Python and dependencies..."
uv python install 3.13
uv sync

Write-Host "Downloading face models..."
uv run python -c "import camera"

if (-not (Select-String -Path .env -Pattern '^GEMINI_API_KEY=.' -Quiet -ErrorAction SilentlyContinue)) {
    $key = Read-Host "Gemini API key"
    Set-Content -Path .env -Value "GEMINI_API_KEY=$key" -Encoding ascii
}

Write-Host "Done. Start KAIRA with start.bat"
