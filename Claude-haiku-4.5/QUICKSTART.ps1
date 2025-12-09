# Quick Start Script - Tag Aggregation Service v2
# One-command setup and validation
# Usage: .\QUICKSTART.ps1

param(
    [switch]$SkipTests = $false,
    [switch]$StartService = $false
)

Write-Host @"
╔═══════════════════════════════════════════════════════════════════╗
║                                                                   ║
║    Tag Aggregation Service v2 - Greenfield Replacement           ║
║    Quick Start Guide                                              ║
║                                                                   ║
╚═══════════════════════════════════════════════════════════════════╝
"@ -ForegroundColor Cyan

$ProjectRoot = $PSScriptRoot

# Step 1: Check Python
Write-Host "`n[Step 1/5] Checking Python installation..." -ForegroundColor Yellow
$pythonVersion = python --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Python not found. Please install Python 3.9+ first." -ForegroundColor Red
    exit 1
}
Write-Host "✅ $pythonVersion" -ForegroundColor Green

# Step 2: Install dependencies
Write-Host "`n[Step 2/5] Installing dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt -q
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Failed to install dependencies" -ForegroundColor Red
    exit 1
}
Write-Host "✅ Dependencies installed" -ForegroundColor Green

# Step 3: Run tests (unless skipped)
if (-not $SkipTests) {
    Write-Host "`n[Step 3/5] Running test suite..." -ForegroundColor Yellow
    Write-Host "(This may take 1-2 minutes)`n"
    
    pytest tests/ -v -q --tb=short
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "`n✅ All tests passed!" -ForegroundColor Green
    } else {
        Write-Host "`n⚠️  Some tests failed. Check output above." -ForegroundColor Yellow
        $continue = Read-Host "Continue anyway? (y/n)"
        if ($continue -ne "y") {
            exit 1
        }
    }
} else {
    Write-Host "`n[Step 3/5] Skipping tests (--SkipTests flag)" -ForegroundColor Yellow
}

# Step 4: Verify project structure
Write-Host "`n[Step 4/5] Verifying project structure..." -ForegroundColor Yellow
$requiredFiles = @(
    "src/api_v2.py",
    "src/processor.py",
    "src/models.py",
    "tests/test_api_v2.py",
    "README.md",
    "ANALYSIS_REPORT.md",
    "ROLLOUT_STRATEGY.md"
)

$allFilesExist = $true
foreach ($file in $requiredFiles) {
    $path = Join-Path $ProjectRoot $file
    if (-not (Test-Path $path)) {
        Write-Host "❌ Missing: $file" -ForegroundColor Red
        $allFilesExist = $false
    }
}

if ($allFilesExist) {
    Write-Host "✅ Project structure verified" -ForegroundColor Green
} else {
    Write-Host "⚠️  Some files are missing" -ForegroundColor Yellow
}

# Step 5: Summary and next steps
Write-Host "`n[Step 5/5] Setup complete!" -ForegroundColor Yellow

Write-Host @"

╔═══════════════════════════════════════════════════════════════════╗
║                   ✅ SETUP SUCCESSFUL                              ║
╚═══════════════════════════════════════════════════════════════════╝

📁 Project Location: $ProjectRoot

📚 Documentation:
   - README.md              → Quick start guide
   - ANALYSIS_REPORT.md     → Comprehensive system analysis
   - ROLLOUT_STRATEGY.md    → 7-week migration plan
   - PROJECT_SUMMARY.md     → High-level overview

🧪 Testing:
   - Run all tests:          .\scripts\run_tests.ps1
   - Unit tests only:        pytest tests/test_api_v2.py -v
   - Integration tests:      pytest tests/test_integration.py -v
   - Performance tests:      pytest tests/test_performance.py -v

🚀 Start Service:
   uvicorn src.api_v2:app --reload --port 8000

📊 Access After Starting:
   - API Docs:  http://localhost:8000/api/v2/docs
   - Health:    http://localhost:8000/health
   - Metrics:   http://localhost:8000/metrics

💡 Quick Test:
   curl -X POST http://localhost:8000/api/v2/tags \
     -H "Content-Type: application/json" \
     -d '{"tags": ["python", "fastapi", "testing"]}'

"@ -ForegroundColor Cyan

# Optionally start service
if ($StartService) {
    Write-Host "Starting service on http://localhost:8000..." -ForegroundColor Yellow
    Write-Host "Press Ctrl+C to stop`n" -ForegroundColor Gray
    uvicorn src.api_v2:app --reload --port 8000
} else {
    Write-Host "To start the service, run:" -ForegroundColor Yellow
    Write-Host "  uvicorn src.api_v2:app --reload --port 8000`n" -ForegroundColor White
    
    Write-Host "Or rerun with --StartService flag:" -ForegroundColor Yellow
    Write-Host "  .\QUICKSTART.ps1 -StartService`n" -ForegroundColor White
}

Write-Host "Happy coding! 🎉`n" -ForegroundColor Green
