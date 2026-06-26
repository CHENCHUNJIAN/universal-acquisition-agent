[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "SilentlyContinue"

foreach ($Port in @(8100, 3100)) {
  $Connections = Get-NetTCPConnection -LocalPort $Port
  foreach ($Connection in $Connections) {
    Stop-Process -Id $Connection.OwningProcess -Force
  }
}

Write-Host "Stopped local services."
