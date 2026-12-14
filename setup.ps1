# Phase 1 setup for Windows. Run from the VideoPipeline folder:
#     powershell -ExecutionPolicy Bypass -File .\setup.ps1
#
# What it does:
#   1. Creates the pipeline folders (inside this folder only).
#   2. Creates a Python virtual environment in .venv and installs requirements.txt into it.
#   3. For ffmpeg, Tesseract and Node.js: if one is missing, ASKS before installing it
#      system-wide with winget. Answer n to skip and install it yourself.
#   4. Copies .env.example to .env if you don't have one yet.
# It is safe to run more than once.

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

Write-Host "`n== 1. Folders ==" -ForegroundColor Cyan
$dirs = "styles", "fonts", "animator", "animate\in", "animate\out", "1_inbox",
        "2_processing", "3_output", "4_archive", "failed", "tests\sample_job"
foreach ($d in $dirs) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
Write-Host "Folders OK."

Write-Host "`n== 2. Python virtual environment ==" -ForegroundColor Cyan
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "Python was not found. Install Python 3.12 from https://www.python.org/downloads/" -ForegroundColor Red
    Write-Host "(tick 'Add python.exe to PATH' in the installer), open a new PowerShell window, and run this again."
    exit 1
}
if (-not (Test-Path -LiteralPath ".venv\Scripts\python.exe")) {
    Write-Host "Creating .venv (a private copy of Python just for this project)..."
    python -m venv .venv
}
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
Write-Host "Installing Python packages into .venv (a few minutes the first time)..."
& $py -m pip install --upgrade pip --quiet
& $py -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { Write-Host "Package install failed - see the messages above." -ForegroundColor Red; exit 1 }

Write-Host "`n== 3. Programs (ffmpeg, Tesseract, Node.js) ==" -ForegroundColor Cyan
function Install-IfMissing($label, $found, $wingetId) {
    if ($found) { Write-Host "$label is already installed."; return }
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Write-Host "$label is missing and winget isn't available. Install it by hand (winget id: $wingetId)." -ForegroundColor Yellow
        return
    }
    $answer = Read-Host "$label is missing. Install it system-wide with 'winget install $wingetId'? (y/n)"
    if ($answer -eq "y") { winget install --id $wingetId -e --accept-source-agreements --accept-package-agreements }
    else { Write-Host "Skipped $label." -ForegroundColor Yellow }
}
$tess = (Get-Command tesseract -ErrorAction SilentlyContinue) -or
        (Test-Path -LiteralPath "$env:ProgramFiles\Tesseract-OCR\tesseract.exe")
Install-IfMissing "ffmpeg"    ([bool](Get-Command ffmpeg -ErrorAction SilentlyContinue)) "Gyan.FFmpeg"
Install-IfMissing "Tesseract" $tess "UB-Mannheim.TesseractOCR"
Install-IfMissing "Node.js"   ([bool](Get-Command node -ErrorAction SilentlyContinue))   "OpenJS.NodeJS.LTS"

Write-Host "`n== 4. API key file ==" -ForegroundColor Cyan
if (-not (Test-Path -LiteralPath ".env")) {
    Copy-Item -LiteralPath ".env.example" -Destination ".env"
    Write-Host "Created .env - open it in Notepad and paste your Anthropic API key after the = sign."
} else { Write-Host ".env already exists (left untouched)." }

Write-Host "`nSetup finished." -ForegroundColor Green
Write-Host "If anything was just installed, CLOSE this window and open a new PowerShell first. Then run:"
Write-Host "    .\.venv\Scripts\Activate.ps1"
Write-Host "    python pipeline.py doctor"
