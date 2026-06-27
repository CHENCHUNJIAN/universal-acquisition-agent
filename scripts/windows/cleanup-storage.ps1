[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

Set-Location (Resolve-Path "$PSScriptRoot\..\..")

$backendUrl = $env:UIAP_BACKEND_URL
if (-not $backendUrl) {
  $backendUrl = "http://localhost:8100"
}

Write-Host "Requesting UIAP temporary storage cleanup from $backendUrl ..."

try {
  $result = Invoke-RestMethod "$backendUrl/api/storage/cleanup" -Method Post
  $result | ConvertTo-Json -Depth 8
  Write-Host "Storage cleanup completed."
} catch {
  Write-Host "Storage cleanup failed. Start the backend first or check UIAP_BACKEND_URL."
  throw
}
