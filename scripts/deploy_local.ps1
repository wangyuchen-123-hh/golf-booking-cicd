param(
    [ValidateRange(1024, 65535)]
    [int]$Port = 5050,
    [switch]$KeepRunning
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
$BuildDir = Join-Path $ProjectRoot 'build'
$PidFile = Join-Path $BuildDir 'golf-booking.pid'
$StdOutLog = Join-Path $BuildDir 'deploy-app.log'
$StdErrLog = Join-Path $BuildDir 'deploy-app-error.log'

if (-not (Test-Path -LiteralPath $PythonExe)) {
    throw "Python virtual-environment executable not found: $PythonExe"
}

New-Item -ItemType Directory -Path $BuildDir -Force | Out-Null

if (Test-Path -LiteralPath $PidFile) {
    $previousPid = (Get-Content -LiteralPath $PidFile -Raw).Trim()
    if ($previousPid -match '^\d+$') {
        $previousProcess = Get-Process -Id ([int]$previousPid) -ErrorAction SilentlyContinue
        if ($null -ne $previousProcess) {
            Stop-Process -Id $previousProcess.Id -Force
            $previousProcess.WaitForExit(5000)
            Write-Host "Stopped previous deployment process PID=$previousPid"
        }
    }
    Remove-Item -LiteralPath $PidFile -Force
}

$process = Start-Process `
    -FilePath $PythonExe `
    -ArgumentList @('-m', 'flask', '--app', 'app', 'run', '--host', '127.0.0.1', '--port', "$Port") `
    -WorkingDirectory $ProjectRoot `
    -RedirectStandardOutput $StdOutLog `
    -RedirectStandardError $StdErrLog `
    -WindowStyle Hidden `
    -PassThru

Set-Content -LiteralPath $PidFile -Value $process.Id -Encoding ascii
Write-Host "Started golf booking deployment. PID=$($process.Id), URL=http://127.0.0.1:$Port"

$healthUrl = "http://127.0.0.1:$Port/health"
$deadline = (Get-Date).AddSeconds(30)
$lastError = $null

while ((Get-Date) -lt $deadline) {
    try {
        $response = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
        if ($response.status -eq 'ok' -and $response.application -eq 'golf-booking-lab') {
            Write-Host "Health check passed: $($response | ConvertTo-Json -Compress)"
            $login = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/login" -UseBasicParsing -TimeoutSec 5
            if ($login.StatusCode -ne 200) {
                throw "Login page returned HTTP $($login.StatusCode)."
            }
            Write-Host "Business entry check passed: /login returned HTTP 200."
            if (-not $KeepRunning) {
                Stop-Process -Id $process.Id -Force
                $process.WaitForExit(5000)
                Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
                Write-Host "Deployment smoke instance stopped after successful verification."
            }
            exit 0
        }
        $lastError = "Unexpected health response: $($response | ConvertTo-Json -Compress)"
    }
    catch {
        $lastError = $_.Exception.Message
    }
    Start-Sleep -Milliseconds 500
}

if (-not $process.HasExited) {
    Stop-Process -Id $process.Id -Force
}
Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
throw "Deployment health check failed. Last error: $lastError"

