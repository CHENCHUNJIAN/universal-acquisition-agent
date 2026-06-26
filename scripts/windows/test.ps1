[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

Set-Location (Resolve-Path "$PSScriptRoot\..\..")
$env:PATH = "$PSScriptRoot;$env:PATH"

if (-not (Test-Path ".venv")) {
  Write-Host "Virtual environment not found. Run scripts/windows/setup.ps1 first."
  exit 1
}

$env:PYTHONPATH = "$(Resolve-Path 'backend')"
.\.venv\Scripts\python.exe -m pytest backend\app\tests

if (Test-Path "frontend\node_modules") {
  Push-Location frontend
  npm run build
  Pop-Location
}

Write-Host "Tests completed."
