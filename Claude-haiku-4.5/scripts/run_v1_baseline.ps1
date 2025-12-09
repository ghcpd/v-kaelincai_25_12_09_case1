# Run v1 Baseline Collection Script
# Collects metrics from legacy system for comparison
# Usage: .\scripts\run_v1_baseline.ps1

Write-Host "=" -NoNewline; Write-Host ("=" * 69)
Write-Host "Collecting v1 Baseline Metrics"
Write-Host "=" -NoNewline; Write-Host ("=" * 69)

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LegacyPath = Join-Path (Split-Path -Parent $ProjectRoot) "issue_project"
$ResultsDir = Join-Path $ProjectRoot "results"

# Check if legacy project exists
if (-not (Test-Path $LegacyPath)) {
    Write-Host "`n[ERROR] Legacy project not found at: $LegacyPath" -ForegroundColor Red
    Write-Host "Expected structure:" -ForegroundColor Yellow
    Write-Host "  workspace/" -ForegroundColor Yellow
    Write-Host "    ├── issue_project/     (legacy v1)" -ForegroundColor Yellow
    Write-Host "    └── Claude-haiku-4.5/  (v2 replacement)" -ForegroundColor Yellow
    exit 1
}

# Create results directory
if (-not (Test-Path $ResultsDir)) {
    New-Item -ItemType Directory -Path $ResultsDir | Out-Null
}

Write-Host "`nLegacy project found: $LegacyPath"
Write-Host "Collecting baseline metrics...`n"

# Navigate to legacy project
Push-Location $LegacyPath

try {
    # Install dependencies if needed
    if (-not (Test-Path "venv")) {
        Write-Host "Installing legacy dependencies..."
        pip install -r requirements.txt -q
    }

    # Run legacy tests to collect metrics
    Write-Host "Running legacy tests..."
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $outputFile = Join-Path $ResultsDir "results_v1_baseline_$timestamp.txt"
    
    pytest tests/ -v --tb=short | Tee-Object -FilePath $outputFile

    # Extract key metrics
    Write-Host "`n" + ("=" * 70)
    Write-Host "v1 Baseline Summary"
    Write-Host ("=" * 70)
    
    $content = Get-Content $outputFile
    $passed = ($content | Select-String "passed").Count
    $failed = ($content | Select-String "failed").Count
    
    Write-Host "Tests Passed: $passed" -ForegroundColor $(if ($passed -gt 0) { "Green" } else { "Yellow" })
    Write-Host "Tests Failed: $failed" -ForegroundColor $(if ($failed -gt 0) { "Red" } else { "Green" })
    
    # Create JSON summary
    $summary = @{
        timestamp = $timestamp
        version = "v1-legacy"
        tests = @{
            passed = $passed
            failed = $failed
            total = $passed + $failed
        }
        known_issues = @(
            "Non-deterministic output (set ordering)",
            "Cross-process inconsistency",
            "Idempotency violations"
        )
    } | ConvertTo-Json -Depth 10
    
    $summaryFile = Join-Path $ResultsDir "results_v1_baseline.json"
    $summary | Out-File $summaryFile -Encoding UTF8
    
    Write-Host "`nBaseline results saved to:"
    Write-Host "  - $outputFile"
    Write-Host "  - $summaryFile"
    
} finally {
    Pop-Location
}

Write-Host "`n✅ v1 baseline collection complete" -ForegroundColor Green
