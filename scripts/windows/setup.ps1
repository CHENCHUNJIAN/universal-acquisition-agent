[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

Set-Location (Resolve-Path "$PSScriptRoot\..\..")
$env:PATH = "$PSScriptRoot;$env:PATH"

$PythonCommand = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonCommand) {
  $PythonCommand = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $PythonCommand) {
  throw "Python was not found. Install Python 3.11+ or add it to PATH."
}

if (-not (Test-Path ".venv")) {
  if ($PythonCommand.Name -eq "py.exe") {
    py -3 -m venv .venv
  } else {
    & $PythonCommand.Source -m venv .venv
  }
}

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

.\.venv\Scripts\python.exe -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('crawl4ai') or importlib.util.find_spec('playwright') else 1)"
if ($LASTEXITCODE -eq 0) {
  .\.venv\Scripts\python.exe -m playwright install chromium
} else {
  Write-Host "Crawl4AI/Playwright not installed; skipping Playwright Chromium runtime installation."
}

if (Get-Command npm -ErrorAction SilentlyContinue) {
  Push-Location frontend
  npm install
  Pop-Location
} else {
  Write-Host "Node package manager not found. Frontend dependencies were not installed."
}

Write-Host "Setup completed."
