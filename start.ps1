# Starts the API and the web app, each in its own window.
$root = $PSScriptRoot
if (-not (Test-Path "$root\backend\.env")) { throw "backend\.env is missing. See README.md." }
Start-Process powershell -WorkingDirectory "$root\backend" -ArgumentList '-NoExit', '-Command', '.venv\Scripts\python -m uvicorn app.main:app --port 8000'
Start-Process powershell -WorkingDirectory "$root\frontend" -ArgumentList '-NoExit', '-Command', 'npm.cmd run dev'
Write-Host 'VoiceFlow is starting at http://localhost:5173'
