<#
.SYNOPSIS
    Preflight and official RQ3 heldout evaluation runner (Priority 5).
.USAGE
    .\rq3\run_heldout.ps1
    .\rq3\run_heldout.ps1 -Resume
#>
param(
    [switch]$Resume
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python = Join-Path $RepoRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Virtual environment Python not found at $Python"
}

Set-Location $RepoRoot
$env:PYTHONUTF8 = "1"
$SolcDir = Join-Path $RepoRoot ".solc"
if (Test-Path $SolcDir) {
    $env:SOLCX_BINARY_PATH = $SolcDir
}

Write-Host "[1/5] Checking frozen cohort protocol and clean Git state..." -ForegroundColor Cyan
& $Python rq3\check_protocol.py --require-clean --require-frozen-cohort
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[2/5] Checking dataset manifest..." -ForegroundColor Cyan
& $Python -m core.datapipe check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[3/5] Running pre-heldout gate tests..." -ForegroundColor Cyan
& $Python -m pytest -q rq3\test_check_protocol.py rq3\test_harnesses.py rq3\test_replay_dev.py rq3\test_runner_and_analyzer.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$Protocol = Get-Content -Raw rq3\evaluation_protocol.json | ConvertFrom-Json
$SampleCount = $Protocol.sample_ids.Count
Write-Host "[4/5] Running official RQ3 evaluation (S, D, G on $SampleCount heldout samples)..." -ForegroundColor Cyan
$runArgs = @("-m", "rq3.run_rq3")
if ($Resume) {
    $runArgs += "--resume"
}
& $Python @runArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$pocTests = Get-ChildItem -Path "rq3\poc" -Filter "test_poc_*.py" -ErrorAction SilentlyContinue
if ($pocTests) {
    Write-Host "[4b] Verifying generated pytest PoCs..." -ForegroundColor Cyan
    & $Python -m pytest -q rq3\poc
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "[5/5] Aggregating results..." -ForegroundColor Cyan
& $Python -m rq3.analyze_rq3
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Done. Review rq3\results\summary.md and fill rq3\results\validation.json from validation.template.json." -ForegroundColor Green
