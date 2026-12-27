param([string]$PgBin = 'C:\Program Files\PostgreSQL\16\bin', [switch]$BrowserOnly, [string]$ScreenshotDir)
$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$tempRoot = Join-Path $env:TEMP ('anar-qa-' + [guid]::NewGuid().ToString('N'))
$data = Join-Path $tempRoot 'data'
$server = $null
$primaryError = $null
New-Item -ItemType Directory -Path $tempRoot | Out-Null
try {
    if ((Test-NetConnection 127.0.0.1 -Port 55439 -InformationLevel Quiet -WarningAction SilentlyContinue) -or
        (Test-NetConnection 127.0.0.1 -Port 18488 -InformationLevel Quiet -WarningAction SilentlyContinue)) { throw 'QA ports are already in use' }
    & (Join-Path $PgBin 'initdb.exe') -D $data -U anar_test_user -A trust --no-locale -E UTF8 | Out-Null
    if (-not (Test-Path (Join-Path $data 'PG_VERSION'))) { throw 'initdb failed' }
    $ctl = Start-Process (Join-Path $PgBin 'pg_ctl.exe') -ArgumentList @('-D', $data, '-l', (Join-Path $tempRoot 'postgres.log'), '-o', '"-h 127.0.0.1 -p 55439"', '-t', '15', '-w', 'start') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $tempRoot 'ctl.out') -RedirectStandardError (Join-Path $tempRoot 'ctl.err') -PassThru
    $pgReady = $false
    for ($i = 0; $i -lt 25; $i++) {
        & (Join-Path $PgBin 'pg_isready.exe') -h 127.0.0.1 -p 55439 -U anar_test_user -d postgres *> $null
        $pgReady = $LASTEXITCODE -eq 0
        if ($pgReady) { break }
        Start-Sleep -Seconds 1
    }
    if (-not $pgReady) {
        foreach ($logName in @('ctl.out', 'ctl.err', 'postgres.log')) {
            $logPath = Join-Path $tempRoot $logName
            if (Test-Path -LiteralPath $logPath) { Write-Output ("PostgreSQL " + $logName + ": " + (Get-Content -LiteralPath $logPath -Raw)) }
        }
        throw 'PostgreSQL failed to start'
    }
    if (-not $ctl.HasExited) { $ctl.Kill(); $ctl.WaitForExit(5000) | Out-Null }
    foreach ($database in @('anar_test_local', 'anar_test_browser')) {
        & (Join-Path $PgBin 'createdb.exe') -h 127.0.0.1 -p 55439 -U anar_test_user $database
        if ($LASTEXITCODE -ne 0) { throw 'createdb failed' }
    }
    $env:UV_CACHE_DIR = Join-Path $env:TEMP 'anar-uv-cache'
    $env:TEST_DATABASE_URL = 'postgresql://anar_test_user@127.0.0.1:55439/anar_test_local'
    $env:ANAR_TEST_DATABASE_ISOLATED = '1'
    $env:APP_ENV = 'testing'
    $env:SECRET_KEY = 'synthetic-browser-test-secret-only'
    $env:TELEGRAM_BOT_TOKEN = '123456:synthetic-browser-token'
    $env:MINIAPP_URL = 'https://example.test/miniapp/'
    $env:MINIAPP_SESSION_COOKIE_SECURE = 'false'
    $env:ADM_IDS = '123456'
    $env:MINIAPP_DATABASE_URL = ''
    if (-not $BrowserOnly) {
        & uv run --no-sync python -m unittest discover -s tests
        if ($LASTEXITCODE -ne 0) { throw 'Unit or integration tests failed' }
    }
    $env:MINIAPP_DATABASE_URL = 'postgresql+asyncpg://anar_test_user@127.0.0.1:55439/anar_test_browser'
    $env:TELEGRAM_BOT_TOKEN = '123456:synthetic-browser-token'
    $env:MINIAPP_URL = 'https://example.test/miniapp/'
    $env:ADM_IDS = '123456'
    $env:SECRET_KEY = 'synthetic-browser-test-secret-only'
    $env:MINIAPP_SESSION_COOKIE_SECURE = 'false'
    # Avoid contacting Telegram while exercising the real launcher and worker.
    @'
import asyncio
import miniapp.bot
import uvicorn
original_config = uvicorn.Config
def test_config(*args, **kwargs):
    kwargs['port'] = 18488
    return original_config(*args, **kwargs)
uvicorn.Config = test_config
async def offline_bot(settings=None, *, handle_signals=True):
    await asyncio.Event().wait()
miniapp.bot.run_bot = offline_bot
'@ | Set-Content -LiteralPath (Join-Path $tempRoot 'sitecustomize.py') -Encoding utf8
    $env:PYTHONPATH = "$tempRoot;$root"
    $server = Start-Process (Get-Command uv).Source -ArgumentList @('run', '--no-sync', 'main.py') -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput (Join-Path $tempRoot 'server.out') -RedirectStandardError (Join-Path $tempRoot 'server.err') -PassThru
    $ready = $false
    for ($i = 0; $i -lt 60; $i++) {
        try { $ready = (Invoke-WebRequest 'http://127.0.0.1:18488/health/ready' -TimeoutSec 2).StatusCode -eq 200 } catch { }
        if ($ready) { break }
        if ($server.HasExited) { break }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { Get-Content (Join-Path $tempRoot 'server.err'); throw 'Launcher did not become ready' }
    & (Join-Path $PgBin 'psql.exe') -h 127.0.0.1 -p 55439 -U anar_test_user -d anar_test_browser -v ON_ERROR_STOP=1 -f (Join-Path $root 'tests/browser_fixture.sql') | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Browser fixture failed' }
    $env:BROWSER_TEST_URL = 'http://127.0.0.1:18488'
    $env:BROWSER_TEST_OUTPUT = if ($ScreenshotDir) { $ScreenshotDir } else { Join-Path $root 'docs/qa/mobile-shell' }
    & uv run --no-sync python -m tests.browser_playwright
    if ($LASTEXITCODE -ne 0) { throw 'Browser smoke failed' }
    $env:ANAR_NAV_SCREENSHOT_DIR = if ($ScreenshotDir) { Join-Path $ScreenshotDir 'liquid-glass-navigation' } else { Join-Path $root 'docs/qa/liquid-glass-navigation' }
    $env:ANAR_NAV_VIDEO_DIR = Join-Path $env:ANAR_NAV_SCREENSHOT_DIR 'video'
    & uv run --no-sync python -m unittest tests.browser_client_navigation tests.browser_paid_access
    if ($LASTEXITCODE -ne 0) { throw 'Client navigation or access browser regression failed' }
} catch {
    $primaryError = $_
    Write-Output ("QA failure before cleanup: " + $_.Exception.Message)
} finally {
    if ($server -and -not $server.HasExited) { & taskkill /PID $server.Id /T /F | Out-Null }
    if (Test-Path (Join-Path $data 'postmaster.pid')) {
        $stop = Start-Process (Join-Path $PgBin 'pg_ctl.exe') -ArgumentList @('-D', $data, '-m', 'fast', '-t', '90', '-w', 'stop') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $tempRoot 'stop.out') -RedirectStandardError (Join-Path $tempRoot 'stop.err') -PassThru
        $finished = $stop.WaitForExit(100000)
        $stoppedByLog = (Test-Path (Join-Path $tempRoot 'stop.out')) -and
            (Select-String -LiteralPath (Join-Path $tempRoot 'stop.out') -SimpleMatch 'server stopped' -Quiet) -and
            -not (Test-Path (Join-Path $data 'postmaster.pid'))
        if ((-not $finished -or $stop.ExitCode -ne 0) -and -not $stoppedByLog) {
            if (-not $primaryError) { $primaryError = [System.Exception]::new('Temporary PostgreSQL did not stop') }
            Write-Output 'QA cleanup warning: temporary PostgreSQL may still be running'
        }
    }
    $resolved = [IO.Path]::GetFullPath($tempRoot)
    $prefix = [IO.Path]::GetFullPath($env:TEMP).TrimEnd('\') + '\anar-qa-'
    if ($resolved.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { Remove-Item -LiteralPath $resolved -Recurse -Force }
}
if ($primaryError) { throw $primaryError }
