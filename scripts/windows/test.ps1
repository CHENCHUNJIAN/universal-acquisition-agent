[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

Set-Location (Resolve-Path "$PSScriptRoot\..\..")
$env:PATH = "$PSScriptRoot;$env:PATH"
$TempRoot = Join-Path (Resolve-Path ".") ".tmp"
New-Item -ItemType Directory -Force -Path $TempRoot | Out-Null
$env:TEMP = $TempRoot
$env:TMP = $TempRoot

if (-not (Test-Path ".venv")) {
  Write-Host "Virtual environment not found. Run scripts/windows/setup.ps1 first."
  exit 1
}

$env:PYTHONPATH = "$(Resolve-Path 'backend')"
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider backend\app\tests
if ($LASTEXITCODE -ne 0) {
  exit $LASTEXITCODE
}

if (Test-Path "frontend\node_modules") {
  Push-Location frontend
  npm run build
  $BuildExitCode = $LASTEXITCODE
  Pop-Location
  if ($BuildExitCode -ne 0) {
    exit $BuildExitCode
  }
}

Write-Host "Tests completed."
