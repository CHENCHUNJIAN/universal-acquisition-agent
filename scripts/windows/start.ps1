[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

$Root = Resolve-Path "$PSScriptRoot\..\.."
Set-Location $Root
[Environment]::SetEnvironmentVariable("PATH", $null, "Process")
$env:Path = "$PSScriptRoot;$env:Path"

function Stop-PortProcess {
  param([int]$Port)
  $ProcessIds = netstat -ano | Select-String ":$Port" | ForEach-Object { ($_ -split "\s+")[-1] } | Sort-Object -Unique
  foreach ($ProcessId in $ProcessIds) {
    if ($ProcessId -match "^\d+$") {
      Stop-Process -Id ([int]$ProcessId) -Force -ErrorAction SilentlyContinue
    }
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

$env:PYTHONPATH = "$Root\backend"
$BackendOut = Join-Path $Root "storage\logs\backend.out.log"
$BackendErr = Join-Path $Root "storage\logs\backend.err.log"
$BackendArgs = @("-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8100")
Start-Process -FilePath "$Root\.venv\Scripts\python.exe" -ArgumentList $BackendArgs -WorkingDirectory "$Root\backend" -WindowStyle Hidden -RedirectStandardOutput $BackendOut -RedirectStandardError $BackendErr

if (Test-Path "frontend\node_modules") {
  $FrontendOut = Join-Path $Root "storage\logs\frontend.out.log"
  $FrontendErr = Join-Path $Root "storage\logs\frontend.err.log"
  $FrontendCommand = "`$env:Path='$PSScriptRoot;' + `$env:Path; Set-Location '$Root\frontend'; `$env:NEXT_PUBLIC_API_BASE_URL='http://localhost:8100'; npm run dev -- -p 3100"
  $FrontendArgs = "-Command", $FrontendCommand
  Start-Process powershell.exe -ArgumentList $FrontendArgs -WindowStyle Hidden -RedirectStandardOutput $FrontendOut -RedirectStandardError $FrontendErr
} else {
  Write-Host "Frontend dependencies not found. Run scripts/windows/setup.ps1 first."
}

Write-Host "Backend: http://localhost:8100"
Write-Host "Frontend: http://localhost:3100"
