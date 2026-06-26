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

if (Get-Command npm -ErrorAction SilentlyContinue) {
  Push-Location frontend
  npm install
  Pop-Location
} else {
  Write-Host "Node package manager not found. Frontend dependencies were not installed."
}

Write-Host "Setup completed."
