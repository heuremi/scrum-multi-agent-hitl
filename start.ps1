$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$ApiUrl = 'http://127.0.0.1:8000/openapi.json'
$ApiWaitSeconds = 90
$Python = '.venv\Scripts\python.exe'
$RequirementsStamp = '.venv\requirements.sha256'
$PackageLockStamp = 'frontend\node_modules\.package-lock.sha256'

function Stop-WithMessage([string]$Message) {
    Write-Host $Message -ForegroundColor Red
    exit 1
}

function Get-FileSha([string]$Path) {
    (Get-FileHash $Path -Algorithm SHA256).Hash.ToLower()
}

function Test-Stamp([string]$Stamp, [string]$Hash) {
    (Test-Path $Stamp) -and (Get-Content $Stamp -Raw).Trim() -eq $Hash
}

function Find-Python {
    $ErrorActionPreference = 'Continue'
    $candidates = @(
        @{ Exe = 'py'; Args = @('-3.12') },
        @{ Exe = 'py'; Args = @('-3') },
        @{ Exe = 'python'; Args = @() },
        @{ Exe = 'python3'; Args = @() }
    )
    foreach ($candidate in $candidates) {
        if (-not (Get-Command $candidate.Exe -ErrorAction SilentlyContinue)) { continue }
        $supported = & $candidate.Exe @($candidate.Args) -c 'import sys; print(sys.version_info >= (3, 12))' 2>$null
        if ($supported -eq 'True') { return $candidate }
    }
    return $null
}

Push-Location $PSScriptRoot
try {
    if (-not (Test-Path '.env')) {
        Stop-WithMessage "No .env file: copy your team's .env into $PSScriptRoot."
    }

    if (-not (Test-Path $Python)) {
        $base = Find-Python
        if (-not $base) {
            Stop-WithMessage 'Python 3.12 or later is required: install it from https://www.python.org/downloads/ and run this script again.'
        }
        Write-Host 'Creating the virtual environment (.venv)...'
        & $base.Exe @($base.Args) -m venv .venv
        if ($LASTEXITCODE -ne 0) {
            Remove-Item '.venv' -Recurse -Force -ErrorAction SilentlyContinue
            Stop-WithMessage 'Could not create the virtual environment: read the message above.'
        }
    }

    $requirementsHash = Get-FileSha 'requirements.txt'
    if (-not (Test-Stamp $RequirementsStamp $requirementsHash)) {
        Write-Host 'Installing the Python dependencies...'
        & $Python -m pip install --disable-pip-version-check -r requirements.txt
        if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'pip install failed: read the message above.' }
        Set-Content $RequirementsStamp $requirementsHash -NoNewline
    }

    if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
        Stop-WithMessage 'Node.js is required: install it from https://nodejs.org and run this script again.'
    }
    $nodeVersion = [version]((& node --version).Trim().TrimStart('v'))
    if (-not (($nodeVersion.Major -eq 22 -and $nodeVersion.Minor -ge 22) -or $nodeVersion.Major -ge 24)) {
        Stop-WithMessage "Node.js $nodeVersion is installed; the frontend needs 22 (from 22.22) or 24 and later."
    }

    $packageLockHash = Get-FileSha 'frontend\package-lock.json'
    if (-not (Test-Stamp $PackageLockStamp $packageLockHash)) {
        Write-Host 'Installing the frontend dependencies...'
        Push-Location 'frontend'
        try { npm ci } finally { Pop-Location }
        if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'npm ci failed: read the message above.' }
        Set-Content $PackageLockStamp $packageLockHash -NoNewline
    }

    if (-not (Get-Command opencode -ErrorAction SilentlyContinue)) {
        Write-Host 'OpenCode is not installed: the Developer will not work until you install it.' -ForegroundColor Yellow
    }

    Write-Host 'Starting the API...'
    $api = Start-Process -FilePath $Python -ArgumentList 'main.py', 'api' -NoNewWindow -PassThru
    try {
        $deadline = (Get-Date).AddSeconds($ApiWaitSeconds)
        while ($true) {
            if ($api.HasExited) { Stop-WithMessage 'The API stopped before it was ready: read the message above.' }
            try {
                $null = Invoke-WebRequest $ApiUrl -UseBasicParsing -TimeoutSec 2
                break
            } catch { }
            if ((Get-Date) -gt $deadline) { Stop-WithMessage "The API did not answer in $ApiWaitSeconds seconds." }
            Start-Sleep -Milliseconds 500
        }

        Write-Host 'Starting the frontend. Ctrl+C stops the frontend and the API.'
        Push-Location 'frontend'
        try { node 'node_modules\vite\bin\vite.js' --open } finally { Pop-Location }
    } finally {
        if (-not $api.HasExited -and -not $api.WaitForExit(5000)) {
            taskkill /PID $api.Id /T /F | Out-Null
        }
    }
} finally {
    Pop-Location
}
