param(
  [string]$BaseUrl = "http://localhost:8100",
  [int]$TimeoutSeconds = 60,
  [switch]$NoStartBackend
)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

$Root = Resolve-Path "$PSScriptRoot\..\.."
Set-Location $Root

function Import-DotEnv {
  param([string]$Path)
  if (-not (Test-Path $Path)) {
    return
  }
  Get-Content -LiteralPath $Path -Encoding UTF8 | ForEach-Object {
    $Line = $_.Trim()
    if (-not $Line -or $Line.StartsWith("#") -or -not $Line.Contains("=")) {
      return
    }
    $Parts = $Line.Split("=", 2)
    $Name = $Parts[0].Trim()
    $Value = $Parts[1].Trim()
    if (($Value.StartsWith('"') -and $Value.EndsWith('"')) -or ($Value.StartsWith("'") -and $Value.EndsWith("'"))) {
      $Value = $Value.Substring(1, $Value.Length - 2)
    }
    [Environment]::SetEnvironmentVariable($Name, $Value, "Process")
  }
}

function Invoke-UiapJson {
  param(
    [string]$Method,
    [string]$Path,
    [object]$Body = $null
  )
  $Uri = "$BaseUrl$Path"
  try {
    if ($null -eq $Body) {
      return Invoke-RestMethod -Method $Method -Uri $Uri -TimeoutSec 60
    }
    $Json = $Body | ConvertTo-Json -Depth 20
    return Invoke-RestMethod -Method $Method -Uri $Uri -ContentType "application/json; charset=utf-8" -Body $Json -TimeoutSec 120
  } catch {
    $Message = $_.Exception.Message
    if ($_.ErrorDetails -and $_.ErrorDetails.Message) {
      $Message = "$Message`n$($_.ErrorDetails.Message)"
    }
    throw "Request failed: $Method $Uri`n$Message"
  }
}

function Test-BackendReady {
  try {
    $Health = Invoke-RestMethod -Method GET -Uri "$BaseUrl/health" -TimeoutSec 3
    return $Health.status -eq "ok"
  } catch {
    return $false
  }
}

function Start-Backend {
  if (-not (Test-Path ".venv")) {
    throw "Virtual environment not found. Run scripts/windows/setup.ps1 first, or start backend manually with UIAP_CAPABILITY_RUNTIME_ENABLED=true."
  }
  New-Item -ItemType Directory -Force -Path "storage\logs" | Out-Null
  $env:PYTHONPATH = "$Root\backend"
  $BackendOut = Join-Path $Root "storage\logs\capability-runtime-backend.out.log"
  $BackendErr = Join-Path $Root "storage\logs\capability-runtime-backend.err.log"
  $BackendArgs = @("-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8100")
  Start-Process -FilePath "$Root\.venv\Scripts\python.exe" -ArgumentList $BackendArgs -WorkingDirectory "$Root\backend" -WindowStyle Hidden -RedirectStandardOutput $BackendOut -RedirectStandardError $BackendErr
  Write-Host "Backend starting with UIAP_CAPABILITY_RUNTIME_ENABLED=true ..."
  Write-Host "Logs: $BackendOut"
  Write-Host "Logs: $BackendErr"
}

function Wait-BackendReady {
  $Deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while ((Get-Date) -lt $Deadline) {
    if (Test-BackendReady) {
      return
    }
    Start-Sleep -Seconds 2
  }
  throw "Backend did not become ready within $TimeoutSeconds seconds. Start it manually with UIAP_CAPABILITY_RUNTIME_ENABLED=true and rerun this script."
}

function Selected-ProvidersFromDecisionTrace {
  param([object]$DecisionTrace)
  $Selected = @()
  if ($DecisionTrace.candidate_sources) {
    $Selected += @($DecisionTrace.candidate_sources | Where-Object { $_.selected } | ForEach-Object { $_.provider_id })
  }
  if ($DecisionTrace.capabilities) {
    foreach ($Capability in @($DecisionTrace.capabilities)) {
      $CapabilitySelected = @($Capability.decision_trace.candidate_sources | Where-Object { $_.selected } | ForEach-Object { $_.provider_id })
      foreach ($ProviderId in $CapabilitySelected) {
        $Selected += "$($Capability.capability_id):$ProviderId"
      }
    }
  }
  return @($Selected | Where-Object { $_ })
}

function Print-TraceSummary {
  param([object[]]$Trace)
  $Rows = @($Trace | Where-Object { $_.capability_id } | Select-Object `
    @{Name = "capability_id"; Expression = { $_.capability_id } },
    @{Name = "provider_id"; Expression = { $_.provider_id } },
    @{Name = "status"; Expression = { $_.status } },
    @{Name = "capability_status"; Expression = { $_.capability_status } },
    @{Name = "capability_items_count"; Expression = { $_.capability_items_count } },
    @{Name = "required"; Expression = { $_.capability_required } },
    @{Name = "error"; Expression = { $_.capability_error } })
  if ($Rows.Count -eq 0) {
    throw "No capability_id entries found in execution_trace. The backend may already be running without UIAP_CAPABILITY_RUNTIME_ENABLED=true. Stop backend and rerun this script so it can start backend with the flag."
  }
  $Rows | Format-Table -AutoSize | Out-String | Write-Host
}

Import-DotEnv -Path (Join-Path $Root ".env")
$env:UIAP_CAPABILITY_RUNTIME_ENABLED = "true"

Write-Host "Capability Runtime manual verification"
Write-Host "Base URL: $BaseUrl"
Write-Host "UIAP_CAPABILITY_RUNTIME_ENABLED=true"

if (-not (Test-BackendReady)) {
  if ($NoStartBackend) {
    throw "Backend is not reachable at $BaseUrl. Start backend manually with UIAP_CAPABILITY_RUNTIME_ENABLED=true, then rerun this script."
  }
  Start-Backend
  Wait-BackendReady
} else {
  Write-Host "Backend is already running. If this check fails, restart backend with UIAP_CAPABILITY_RUNTIME_ENABLED=true."
}

$SubmitBody = @{
  intent = "research_ai_company"
  target = "Microsoft"
  output_formats = @("json", "markdown", "html")
}

Write-Host ""
Write-Host "Submitting Product API task ..."
$Submitted = Invoke-UiapJson -Method POST -Path "/api/tasks/submit" -Body $SubmitBody
$TaskId = $Submitted.task_id
if (-not $TaskId) {
  throw "Submit response did not include task_id. Response: $($Submitted | ConvertTo-Json -Depth 20)"
}
Write-Host "task_id: $TaskId"

Write-Host "Fetching task ..."
$Task = Invoke-UiapJson -Method GET -Path "/api/tasks/$TaskId"
Write-Host "Fetching task result ..."
$Result = Invoke-UiapJson -Method GET -Path "/api/tasks/$TaskId/result"

$SelectedProviders = Selected-ProvidersFromDecisionTrace -DecisionTrace $Task.decision_trace
$OutputPaths = @($Result.outputs | ForEach-Object { $_.file_path } | Where-Object { $_ })

Write-Host ""
Write-Host "Verification summary"
Write-Host "status: $($Task.status)"
Write-Host "provider_id: $($Result.provider_id)"
Write-Host "decision_trace selected provider: $($SelectedProviders -join ', ')"
Write-Host ""
Write-Host "execution_trace capabilities:"
Print-TraceSummary -Trace @($Result.execution_trace)

Write-Host "outputs file_path:"
if ($OutputPaths.Count -eq 0) {
  Write-Host "  (none)"
} else {
  $OutputPaths | ForEach-Object { Write-Host "  $_" }
}

if ($Task.status -notin @("completed", "setup_required", "failed", "error_unknown")) {
  throw "Unexpected task status: $($Task.status)"
}

Write-Host ""
Write-Host "Capability Runtime manual verification finished."
