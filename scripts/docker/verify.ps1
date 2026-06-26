[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

docker compose up --build -d
Start-Sleep -Seconds 10
Invoke-RestMethod http://localhost:8100/health
Invoke-RestMethod http://localhost:8100/api/providers
Write-Host "Docker verification completed."
