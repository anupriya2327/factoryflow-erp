# One command, local run on Windows (PowerShell):  .\start.ps1   ->  http://localhost:8000
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) { py -3.12 -m venv .venv }
.\.venv\Scripts\pip install -q -r requirements.txt
if (-not (Test-Path frontend\dist)) { Push-Location frontend; npm ci; npm run build; Pop-Location }
Set-Location backend
if (-not (Test-Path data\factoryflow.db)) { ..\.venv\Scripts\python -m app.cli reset }
..\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
