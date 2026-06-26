[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

$Root = Resolve-Path "$PSScriptRoot\..\.."
Set-Location $Root
$env:PATH = "$PSScriptRoot;$env:PATH"

function Stop-PortProcess {
  param([int]$Port)
  $Connections = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue
  foreach ($Connection in $Connections) {
    Stop-Process -Id $Connection.OwningProcess -Force -ErrorAction SilentlyContinue
  }
}

if (-not (Test-Path ".venv")) {
  Write-Host "Virtual environment not found. Run scripts/windows/setup.ps1 first."
  exit 1
}

New-Item -ItemType Directory -Force -Path "storage\logs" | Out-Null

Stop-PortProcess -Port 8100
Stop-PortProcess -Port 3100

$NextCache = Join-Path $Root "frontend\.next"
$NodeCache = Join-Path $Root "frontend\node_modules\.cache"
if (Test-Path $NextCache) {
  Remove-Item -LiteralPath $NextCache -Recurse -Force
}
if (Test-Path $NodeCache) {
  Remove-Item -LiteralPath $NodeCache -Recurse -Force
}

$BackendArgs = "-NoExit", "-Command", "Set-Location '$Root\backend'; `$env:PYTHONPATH='$Root\backend'; ..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8100"
Start-Process powershell.exe -ArgumentList $BackendArgs -WindowStyle Hidden

if (Test-Path "frontend\node_modules") {
  $FrontendCommand = "`$env:PATH='$PSScriptRoot;' + `$env:PATH; Set-Location '$Root\frontend'; `$env:NEXT_PUBLIC_API_BASE_URL='http://localhost:8100'; npm run dev -- -p 3100"
  $FrontendArgs = "-NoExit", "-Command", $FrontendCommand
  Start-Process powershell.exe -ArgumentList $FrontendArgs -WindowStyle Hidden
} else {
  Write-Host "Frontend dependencies not found. Run scripts/windows/setup.ps1 first."
}

Write-Host "Backend: http://localhost:8100"
Write-Host "Frontend: http://localhost:3100"
