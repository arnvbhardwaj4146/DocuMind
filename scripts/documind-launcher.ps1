param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("start", "stop")]
    [string]$Action
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$RuntimeDir = Join-Path $ProjectRoot ".documind-runtime"
$PidFile = Join-Path $RuntimeDir "pids.json"
$BackendUrl = "http://127.0.0.1:8000/api/health"
$FrontendBindUrl = "http://127.0.0.1:5173"
$BrowserUrl = "http://localhost:5173"

function Fail-Launcher {
    param([string]$Message)
    Write-Host ""
    Write-Host "[DocuMind ERROR] $Message" -ForegroundColor Red
    exit 1
}

function Test-PortListening {
    param([int]$Port)
    try {
        $listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
        if (($listeners | Where-Object { $_.Port -eq $Port } | Measure-Object).Count -gt 0) {
            return $true
        }
    } catch {
        # Fallback to direct loopback TCP connect probe below
    }
    $client = $null
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $async = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        if ($async.AsyncWaitHandle.WaitOne(250, $false)) {
            $client.EndConnect($async)
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        if ($client) { $client.Dispose() }
    }
}

function Test-HttpReady {
    param([string]$Url)
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
        return ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400)
    } catch {
        return $false
    }
}

function Test-BackendHealthOk {
    try {
        $resp = Invoke-WebRequest -Uri $BackendUrl -UseBasicParsing -TimeoutSec 2
        if ($resp.StatusCode -ne 200) { return $false }
        $json = $resp.Content | ConvertFrom-Json
        return ($json.status -eq "ok")
    } catch {
        return $false
    }
}

function Get-ProcessStartIso {
    param([System.Diagnostics.Process]$Process)
    return $Process.StartTime.ToUniversalTime().ToString("o")
}

function Get-VerifiedProcess {
    param(
        [int]$ProcessId,
        [string]$ExpectedNamePattern,
        [string]$ExpectedPath,
        [string]$ExpectedStartIso,
        [string]$ExpectedCmdSubstring
    )
    if ($ProcessId -le 0) { return $null }
    $proc = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if (-not $proc) { return $null }
    if (-not ($proc.ProcessName -match $ExpectedNamePattern)) { return $null }

    try {
        if ($ExpectedStartIso -and (Get-ProcessStartIso -Process $proc) -ne $ExpectedStartIso) {
            return $null
        }
        if ($ExpectedPath -and $proc.Path -and ($proc.Path -ine $ExpectedPath)) {
            return $null
        }
    } catch {
        return $null
    }

    # Verify command line via CIM when available; do not fail if CIM is unavailable
    try {
        $cimProc = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction Stop
        if ($cimProc -and $cimProc.CommandLine -and (-not $cimProc.CommandLine.Contains($ExpectedCmdSubstring))) {
            return $null
        }
    } catch {
        # StartTime + ProcessName + Executable Path already verified above
    }
    return $proc
}

function Read-PidState {
    if (-not (Test-Path -LiteralPath $PidFile)) { return $null }
    try {
        return Get-Content -LiteralPath $PidFile -Raw -Encoding UTF8 | ConvertFrom-Json
    } catch {
        return $null
    }
}

function Save-PidState {
    param(
        [int]$BackendPid,
        [string]$BackendStartIso,
        [string]$BackendPath,
        [int]$FrontendPid,
        [string]$FrontendStartIso,
        [string]$FrontendPath
    )
    New-Item -ItemType Directory -Force -Path $RuntimeDir | Out-Null
    $state = [ordered]@{
        projectRoot      = $ProjectRoot
        backendPid       = $BackendPid
        backendStartIso  = $BackendStartIso
        backendPath      = $BackendPath
        frontendPid      = $FrontendPid
        frontendStartIso = $FrontendStartIso
        frontendPath     = $FrontendPath
        startedAt        = (Get-Date).ToString("o")
    }
    $state | ConvertTo-Json | Set-Content -LiteralPath $PidFile -Encoding UTF8
}

function Open-DocuMindBrowser {
    if ($env:DOCUMIND_SKIP_BROWSER -eq "1") {
        Write-Host "[DocuMind] Ready at $BrowserUrl (browser open skipped by DOCUMIND_SKIP_BROWSER=1)."
        return
    }
    Write-Host "[DocuMind] Opening $BrowserUrl in your default browser..."
    Start-Process $BrowserUrl | Out-Null
}

function Stop-TrackedProcess {
    param(
        [int]$ProcessId,
        [string]$Role,
        [string]$ExpectedNamePattern,
        [string]$ExpectedPath,
        [string]$ExpectedStartIso,
        [string]$ExpectedCmdSubstring
    )
    if ($ProcessId -le 0) { return }
    $rawProc = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if (-not $rawProc) {
        Write-Host "[DocuMind] $Role process (PID $ProcessId) is already stopped."
        return
    }
    $verified = Get-VerifiedProcess `
        -ProcessId $ProcessId `
        -ExpectedNamePattern $ExpectedNamePattern `
        -ExpectedPath $ExpectedPath `
        -ExpectedStartIso $ExpectedStartIso `
        -ExpectedCmdSubstring $ExpectedCmdSubstring

    if (-not $verified) {
        Write-Host "[DocuMind] Skipping PID $ProcessId for ${Role}: process identity ($($rawProc.ProcessName)) does not match DocuMind." -ForegroundColor Yellow
        return
    }
    Write-Host "[DocuMind] Stopping $Role (PID $ProcessId)..."
    try {
        $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ProcessId" -ErrorAction SilentlyContinue
        foreach ($child in $children) {
            Stop-Process -Id ([int]$child.ProcessId) -Force -ErrorAction SilentlyContinue
        }
    } catch {
        # Child enumeration via CIM optional; direct PID stop follows
    }
    Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
}

function Invoke-Stop {
    $state = Read-PidState
    if (-not $state) {
        Write-Host "[DocuMind] No active DocuMind launcher PID file found. Nothing to stop."
        exit 0
    }
    Stop-TrackedProcess `
        -ProcessId ([int]$state.frontendPid) `
        -Role "Frontend (Vite)" `
        -ExpectedNamePattern "^node$" `
        -ExpectedPath ([string]$state.frontendPath) `
        -ExpectedStartIso ([string]$state.frontendStartIso) `
        -ExpectedCmdSubstring "vite"
    Stop-TrackedProcess `
        -ProcessId ([int]$state.backendPid) `
        -Role "Backend (FastAPI)" `
        -ExpectedNamePattern "^python$" `
        -ExpectedPath ([string]$state.backendPath) `
        -ExpectedStartIso ([string]$state.backendStartIso) `
        -ExpectedCmdSubstring "backend.main:app"

    Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
    Write-Host "[DocuMind] DocuMind services stopped. Your database and uploaded files are preserved."
    exit 0
}

function Assert-Prerequisites {
    $pythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $pythonExe)) {
        Fail-Launcher "Python virtual environment not found at '$pythonExe'. Run: python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r backend/requirements.txt"
    }
    & $pythonExe -c "import fastapi, uvicorn" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Fail-Launcher "Backend Python packages (fastapi/uvicorn) are missing in .venv. Run: .\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt"
    }

    $nodeCmd = Get-Command node.exe -ErrorAction SilentlyContinue
    if (-not $nodeCmd) {
        Fail-Launcher "Node.js (node.exe) was not found in PATH. Install Node.js 18+ and run 'npm install' inside frontend\."
    }
    $viteScript = Join-Path $ProjectRoot "frontend\node_modules\vite\bin\vite.js"
    if (-not (Test-Path -LiteralPath $viteScript)) {
        Fail-Launcher "Frontend dependencies not found. Run 'npm install' inside '$ProjectRoot\frontend'."
    }

    $envFile = Join-Path $ProjectRoot ".env"
    $envExample = Join-Path $ProjectRoot ".env.example"
    if (-not (Test-Path -LiteralPath $envFile)) {
        if (Test-Path -LiteralPath $envExample) {
            Copy-Item -LiteralPath $envExample -Destination $envFile
            Write-Host "[DocuMind] Created .env from .env.example (edit AI_API_KEY in .env later to enable AI summaries/Q&A)."
        } else {
            Fail-Launcher "Missing .env and .env.example in '$ProjectRoot'."
        }
    }

    return @{
        PythonExe  = $pythonExe
        NodeExe    = $nodeCmd.Source
        ViteScript = $viteScript
    }
}

function Invoke-Start {
    $paths = Assert-Prerequisites
    New-Item -ItemType Directory -Force -Path $RuntimeDir | Out-Null

    $state = Read-PidState
    $backendProc = if ($state) {
        Get-VerifiedProcess -ProcessId ([int]$state.backendPid) -ExpectedNamePattern "^python$" -ExpectedPath ([string]$state.backendPath) -ExpectedStartIso ([string]$state.backendStartIso) -ExpectedCmdSubstring "backend.main:app"
    } else { $null }
    $frontendProc = if ($state) {
        Get-VerifiedProcess -ProcessId ([int]$state.frontendPid) -ExpectedNamePattern "^node$" -ExpectedPath ([string]$state.frontendPath) -ExpectedStartIso ([string]$state.frontendStartIso) -ExpectedCmdSubstring "vite"
    } else { $null }

    $backendAlive = ($null -ne $backendProc) -and (Test-BackendHealthOk)
    $frontendAlive = ($null -ne $frontendProc) -and (Test-HttpReady -Url $FrontendBindUrl)

    if ($backendAlive -and $frontendAlive) {
        Write-Host "[DocuMind] DocuMind is already running (Backend PID $($backendProc.Id), Frontend PID $($frontendProc.Id))."
        Open-DocuMindBrowser
        exit 0
    }

    if ((-not $backendAlive) -and (Test-PortListening -Port 8000)) {
        Fail-Launcher "Port 8000 is already in use by another process. Close that application before starting DocuMind."
    }
    if ((-not $frontendAlive) -and (Test-PortListening -Port 5173)) {
        Fail-Launcher "Port 5173 is already in use by another process. Close that application before starting DocuMind."
    }

    $backendOutLog = Join-Path $RuntimeDir "backend.out.log"
    $backendErrLog = Join-Path $RuntimeDir "backend.err.log"
    $frontendOutLog = Join-Path $RuntimeDir "frontend.out.log"
    $frontendErrLog = Join-Path $RuntimeDir "frontend.err.log"

    if (-not $backendAlive) {
        Write-Host "[DocuMind] Starting FastAPI backend on 127.0.0.1:8000..."
        $backendProc = Start-Process -FilePath $paths.PythonExe `
            -ArgumentList @("-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000") `
            -WorkingDirectory $ProjectRoot `
            -WindowStyle Hidden `
            -RedirectStandardOutput $backendOutLog `
            -RedirectStandardError $backendErrLog `
            -PassThru
    }

    if (-not $frontendAlive) {
        Write-Host "[DocuMind] Starting React/Vite frontend on 127.0.0.1:5173..."
        $frontendProc = Start-Process -FilePath $paths.NodeExe `
            -ArgumentList @("`"$($paths.ViteScript)`"", "--host", "127.0.0.1", "--port", "5173", "--strictPort") `
            -WorkingDirectory (Join-Path $ProjectRoot "frontend") `
            -WindowStyle Hidden `
            -RedirectStandardOutput $frontendOutLog `
            -RedirectStandardError $frontendErrLog `
            -PassThru
    }

    $backendPid = $backendProc.Id
    $frontendPid = $frontendProc.Id
    $backendStartIso = Get-ProcessStartIso -Process $backendProc
    $frontendStartIso = Get-ProcessStartIso -Process $frontendProc
    Save-PidState `
        -BackendPid $backendPid -BackendStartIso $backendStartIso -BackendPath $paths.PythonExe `
        -FrontendPid $frontendPid -FrontendStartIso $frontendStartIso -FrontendPath $paths.NodeExe

    Write-Host "[DocuMind] Waiting for backend and frontend readiness..."
    $deadline = (Get-Date).AddSeconds(30)
    $ready = $false
    while ((Get-Date) -lt $deadline) {
        $bRunning = Get-Process -Id $backendPid -ErrorAction SilentlyContinue
        $fRunning = Get-Process -Id $frontendPid -ErrorAction SilentlyContinue
        if (-not $bRunning) {
            Stop-TrackedProcess -ProcessId $frontendPid -Role "Frontend (Vite)" -ExpectedNamePattern "^node$" -ExpectedPath $paths.NodeExe -ExpectedStartIso $frontendStartIso -ExpectedCmdSubstring "vite"
            Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
            Fail-Launcher "Backend process exited unexpectedly. Check '$backendErrLog' for details."
        }
        if (-not $fRunning) {
            Stop-TrackedProcess -ProcessId $backendPid -Role "Backend (FastAPI)" -ExpectedNamePattern "^python$" -ExpectedPath $paths.PythonExe -ExpectedStartIso $backendStartIso -ExpectedCmdSubstring "backend.main:app"
            Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
            Fail-Launcher "Frontend process exited unexpectedly. Check '$frontendErrLog' for details."
        }

        if ((Test-BackendHealthOk) -and (Test-HttpReady -Url $FrontendBindUrl)) {
            $ready = $true
            break
        }
        Start-Sleep -Milliseconds 400
    }

    if (-not $ready) {
        Stop-TrackedProcess -ProcessId $frontendPid -Role "Frontend (Vite)" -ExpectedNamePattern "^node$" -ExpectedPath $paths.NodeExe -ExpectedStartIso $frontendStartIso -ExpectedCmdSubstring "vite"
        Stop-TrackedProcess -ProcessId $backendPid -Role "Backend (FastAPI)" -ExpectedNamePattern "^python$" -ExpectedPath $paths.PythonExe -ExpectedStartIso $backendStartIso -ExpectedCmdSubstring "backend.main:app"
        Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
        Fail-Launcher "Timed out waiting for DocuMind services. Check logs in '$RuntimeDir'."
    }

    Write-Host "[DocuMind] Services ready (Backend PID $backendPid, Frontend PID $frontendPid)."
    Open-DocuMindBrowser
    exit 0
}

if ($Action -eq "start") {
    Invoke-Start
} else {
    Invoke-Stop
}
