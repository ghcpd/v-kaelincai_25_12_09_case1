# Run All Tests Script
# Usage: .\scripts\run_tests.ps1

Write-Host "=" -NoNewline; Write-Host ("=" * 69)
Write-Host "Tag Aggregation Service v2 - Test Suite"
Write-Host "=" -NoNewline; Write-Host ("=" * 69)

# Navigate to project root
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

# Check if dependencies are installed
Write-Host "`nChecking dependencies..."
$pythonVersion = python --version 2>&1
Write-Host "Python: $pythonVersion"

if (-not (Get-Command pytest -ErrorAction SilentlyContinue)) {
    Write-Host "`n[ERROR] pytest not found. Installing dependencies..." -ForegroundColor Red
    pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Failed to install dependencies" -ForegroundColor Red
        exit 1
    }
}

# Create results directory
$ResultsDir = Join-Path $ProjectRoot "results"
if (-not (Test-Path $ResultsDir)) {
    New-Item -ItemType Directory -Path $ResultsDir | Out-Null
}

# Run tests with different categories
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"

Write-Host "`n" + ("=" * 70)
Write-Host "Running Unit Tests (test_api_v2.py)"
Write-Host ("=" * 70)
pytest tests/test_api_v2.py -v --tb=short
$unitTestResult = $LASTEXITCODE

Write-Host "`n" + ("=" * 70)
Write-Host "Running Integration Tests (test_integration.py)"
Write-Host ("=" * 70)
pytest tests/test_integration.py -v --tb=short
$integrationTestResult = $LASTEXITCODE

Write-Host "`n" + ("=" * 70)
Write-Host "Running Performance Tests (test_performance.py)"
Write-Host ("=" * 70)
pytest tests/test_performance.py -v --tb=short -m "not slow"
$performanceTestResult = $LASTEXITCODE

# Generate coverage report
Write-Host "`n" + ("=" * 70)
Write-Host "Generating Coverage Report"
Write-Host ("=" * 70)
pytest tests/ --cov=src --cov-report=term --cov-report=html --cov-report=json -q
$coverageResult = $LASTEXITCODE

# Copy coverage results
if (Test-Path "htmlcov") {
    Copy-Item "htmlcov" -Destination (Join-Path $ResultsDir "coverage_$timestamp") -Recurse -Force
    Write-Host "`nCoverage report: $ResultsDir\coverage_$timestamp\index.html" -ForegroundColor Green
}

if (Test-Path "coverage.json") {
    Copy-Item "coverage.json" -Destination (Join-Path $ResultsDir "coverage_$timestamp.json")
}

# Summary
Write-Host "`n" + ("=" * 70)
Write-Host "TEST SUMMARY"
Write-Host ("=" * 70)

$allPassed = $true

if ($unitTestResult -eq 0) {
    Write-Host "[PASS] Unit Tests" -ForegroundColor Green
} else {
    Write-Host "[FAIL] Unit Tests" -ForegroundColor Red
    $allPassed = $false
}

if ($integrationTestResult -eq 0) {
    Write-Host "[PASS] Integration Tests" -ForegroundColor Green
} else {
    Write-Host "[FAIL] Integration Tests" -ForegroundColor Red
    $allPassed = $false
}

if ($performanceTestResult -eq 0) {
    Write-Host "[PASS] Performance Tests" -ForegroundColor Green
} else {
    Write-Host "[FAIL] Performance Tests" -ForegroundColor Red
    $allPassed = $false
}

Write-Host ("=" * 70)

if ($allPassed) {
    Write-Host "`n✅ ALL TESTS PASSED" -ForegroundColor Green
    exit 0
} else {
    Write-Host "`n❌ SOME TESTS FAILED" -ForegroundColor Red
    exit 1
}
