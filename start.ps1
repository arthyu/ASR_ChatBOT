# Starts VoiceFlow: database, Ollama, API and web app. Safe to run again; it skips what is running.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$envFile = "$root\backend\.env"
if (-not (Test-Path $envFile)) { throw "backend\.env is missing. See README.md." }

function Test-Port($port) {
    [bool](Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
}

function Wait-Port($port, $name) {
    foreach ($i in 1..60) {
        if (Test-Port $port) { return }
        Start-Sleep -Milliseconds 500
    }
    throw "$name did not start. Check its window for errors."
}

# The project's own MySQL (data in mysql-data), used only when .env points to port 3307.
if (Select-String -Path $envFile -Pattern '^DATABASE_URL=.*@(127\.0\.0\.1|localhost):3307/' -Quiet) {
    if (-not (Test-Port 3307)) {
        $bin = "$env:ProgramFiles\MySQL\MySQL Server 8.4\bin"
        $data = "$root\mysql-data"
        if (-not (Test-Path "$bin\mysqld.exe")) { throw "MySQL Server 8.4 was not found in $bin" }
        $new = -not (Test-Path $data)
        if ($new) {
            Write-Host 'Creating the database (first run only)...'
            $init = Start-Process "$bin\mysqld.exe" -Wait -PassThru -WindowStyle Hidden -ArgumentList '--no-defaults', '--initialize-insecure', "`"--datadir=$data`""
            if ($init.ExitCode -ne 0) { throw 'MySQL could not create its data folder.' }
        }
        # Local connections only, because this server has no password.
        Start-Process "$bin\mysqld.exe" -WindowStyle Minimized -ArgumentList '--no-defaults', "`"--datadir=$data`"", '--port=3307', '--bind-address=127.0.0.1', '--mysqlx=OFF', '--console'
        Wait-Port 3307 'MySQL'
        if ($new) {
            & "$bin\mysql.exe" --no-defaults -uroot '-h127.0.0.1' -P3307 -e 'CREATE DATABASE voiceflow CHARACTER SET utf8mb4'
            if ($LASTEXITCODE -ne 0) { throw 'MySQL could not create the voiceflow database.' }
        }
    }
    Write-Host 'Database  running'
}

if (-not (Test-Port 11434)) {
    $ollama = "$env:LOCALAPPDATA\Programs\Ollama\ollama app.exe"
    if (Test-Path $ollama) { Start-Process $ollama -WindowStyle Hidden }
    else { Write-Warning 'Ollama is not running, so assistants cannot reply. See README.md.' }
}

if (-not (Test-Port 8000)) {
    Start-Process powershell -WorkingDirectory "$root\backend" -ArgumentList '-NoExit', '-Command', '.venv\Scripts\python -m uvicorn app.main:app --port 8000'
    Wait-Port 8000 'The API'
}
Write-Host 'API       running'

if (-not (Test-Port 5173)) {
    Start-Process powershell -WorkingDirectory "$root\frontend" -ArgumentList '-NoExit', '-Command', 'npm.cmd run dev -- --strictPort'
    Wait-Port 5173 'The web app'
}
Write-Host 'Web app   running'
Write-Host 'Open http://localhost:5173'
