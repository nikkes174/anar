param([string]$PgBin = 'C:\Program Files\PostgreSQL\16\bin')
$ErrorActionPreference = 'Stop'
$tempRoot = Join-Path $env:TEMP ('anar-revision-qa-' + [guid]::NewGuid().ToString('N'))
$data = Join-Path $tempRoot 'data'
$server = $null
$started = $false
New-Item -ItemType Directory -Path $tempRoot | Out-Null
try {
    foreach ($port in @(55440, 18489)) {
        $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $port)
        try { $listener.Start() } finally { $listener.Stop() }
    }
    & (Join-Path $PgBin 'initdb.exe') -D $data -U anar_test_user -A trust --no-locale -E UTF8 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'initdb failed' }
    $ctl = Start-Process (Join-Path $PgBin 'pg_ctl.exe') -ArgumentList @('-D', $data, '-l', (Join-Path $tempRoot 'postgres.log'), '-o', '"-h 127.0.0.1 -p 55440"', '-t', '20', '-w', 'start') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $tempRoot 'ctl.out') -RedirectStandardError (Join-Path $tempRoot 'ctl.err') -PassThru
    for ($i = 0; $i -lt 30; $i++) {
        & (Join-Path $PgBin 'pg_isready.exe') -h 127.0.0.1 -p 55440 -U anar_test_user -d postgres *> $null
        if ($LASTEXITCODE -eq 0) { $started = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $started) { throw 'Temporary PostgreSQL failed to start' }
    if (-not $ctl.HasExited) { $ctl.Kill(); $ctl.WaitForExit(5000) | Out-Null }
    & (Join-Path $PgBin 'createdb.exe') -h 127.0.0.1 -p 55440 -U anar_test_user anar_test_habits_browser
    if ($LASTEXITCODE -ne 0) { throw 'createdb failed' }
    $env:UV_CACHE_DIR = Join-Path $env:TEMP 'anar-uv-cache'
    $env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $env:TEMP 'anar-playwright-browsers'
    $env:MINIAPP_DATABASE_URL = 'postgresql+asyncpg://anar_test_user@127.0.0.1:55440/anar_test_habits_browser'
    $env:ANAR_TEST_DATABASE_ISOLATED = '1'
    $env:APP_ENV = 'testing'
    $env:TELEGRAM_BOT_TOKEN = '123456:synthetic-habit-browser'
    $env:MINIAPP_URL = 'https://example.test/miniapp/'
    $env:MINIAPP_SESSION_COOKIE_SECURE = 'false'
    $env:SECRET_KEY = 'synthetic-habit-browser-secret-only'
    $env:ADM_IDS = '123456'
    $env:BROWSER_TEST_URL = 'http://127.0.0.1:18489'
    & uv run --no-sync python -m miniapp.migrate
    if ($LASTEXITCODE -ne 0) { throw 'Migration failed' }
    & uv run --no-sync python -m tests.habit_browser_seed
    if ($LASTEXITCODE -ne 0) { throw 'Seed failed' }
    $server = Start-Process (Get-Command uv).Source -ArgumentList @('run', '--no-sync', 'uvicorn', 'miniapp.api:app', '--host', '127.0.0.1', '--port', '18489') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $tempRoot 'api.out') -RedirectStandardError (Join-Path $tempRoot 'api.err') -PassThru
    $ready = $false
    for ($i = 0; $i -lt 60; $i++) {
        try { $ready = (Invoke-WebRequest 'http://127.0.0.1:18489/health/ready' -TimeoutSec 2).StatusCode -eq 200 } catch { }
        if ($ready -or $server.HasExited) { break }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw 'Local API failed to start' }
    & uv run --no-sync python -m unittest tests.habit_client_ui_playwright
    if ($LASTEXITCODE -ne 0) { throw 'Client habit browser tests failed' }
} finally {
    if ($server -and -not $server.HasExited) { & taskkill /PID $server.Id /T /F | Out-Null }
    if (Test-Path (Join-Path $data 'postmaster.pid')) {
        $stop = Start-Process (Join-Path $PgBin 'pg_ctl.exe') -ArgumentList @('-D', $data, '-m', 'fast', '-t', '90', '-w', 'stop') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $tempRoot 'stop.out') -RedirectStandardError (Join-Path $tempRoot 'stop.err') -PassThru
        $stop.WaitForExit(100000) | Out-Null
    }
    $resolved = [IO.Path]::GetFullPath($tempRoot)
    $prefix = [IO.Path]::GetFullPath($env:TEMP).TrimEnd('\') + '\anar-revision-qa-'
    if ($resolved.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) -and -not (Test-Path (Join-Path $data 'postmaster.pid'))) {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
