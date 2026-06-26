[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

$Root = Resolve-Path "$PSScriptRoot\..\.."
Set-Location $Root
$env:PATH = "$PSScriptRoot;$env:PATH"

$Connections = Get-NetTCPConnection -LocalPort 3100 -ErrorAction SilentlyContinue
foreach ($Connection in $Connections) {
  Stop-Process -Id $Connection.OwningProcess -Force -ErrorAction SilentlyContinue
}

$NextCache = Join-Path $Root "frontend\.next"
$NodeCache = Join-Path $Root "frontend\node_modules\.cache"
if (Test-Path $NextCache) {
  Remove-Item -LiteralPath $NextCache -Recurse -Force
}
if (Test-Path $NodeCache) {
  Remove-Item -LiteralPath $NodeCache -Recurse -Force
}

Push-Location frontend
npm install
npm run build
Pop-Location

if (Test-Path $NextCache) {
  Remove-Item -LiteralPath $NextCache -Recurse -Force
}

Push-Location frontend
npm run dev -- -p 3100
Pop-Location
