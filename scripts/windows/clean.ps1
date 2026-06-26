[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $Root

$Targets = @(
  "storage\raw",
  "storage\normalized",
  "storage\outputs",
  "storage\screenshots",
  "storage\logs",
  "storage\runs",
  "storage\config"
)

foreach ($Target in $Targets) {
  $ResolvedParent = (Resolve-Path (Split-Path $Target -Parent)).Path
  if (-not $ResolvedParent.StartsWith($Root)) {
    throw "Refusing to clean outside workspace: $ResolvedParent"
  }
  Get-ChildItem -LiteralPath $Target -Force | Where-Object { $_.Name -ne ".gitkeep" } | Remove-Item -Recurse -Force
}

Write-Host "Storage cleaned."
