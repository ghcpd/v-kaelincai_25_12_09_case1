# Run Guide

## One-Command Installation and Testing

Execute in project root directory `c:\BugBash\issue_project`:

```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run all tests (will see failures)
pytest tests/ -v

# 3. Run unit tests only
pytest tests/test_api.py -v

# 4. Run integration test only
pytest tests/test_integration.py -v
```

## Methods to Observe the Bug

### Method 1: Run Failing Tests
```powershell
pytest tests/test_api.py::TestTagAggregation::test_identical_requests_produce_identical_output -v
```

### Method 2: Manual Service Testing
```powershell
# Start service
uvicorn src.api:app --host 127.0.0.1 --port 8000

# Send same request multiple times in new terminal (using PowerShell)
1..10 | ForEach-Object { 
    $response = Invoke-RestMethod -Uri "http://localhost:8000/aggregate-tags" `
        -Method POST `
        -ContentType "application/json" `
        -Body '{"tags":["python","fastapi","testing","bug","set","order"]}'
    Write-Host "Request $_: $($response.tags_csv)"
}
```

### Method 3: Use Different PYTHONHASHSEED
```powershell
# Test 1
$env:PYTHONHASHSEED="0"
python -c "import sys; sys.path.insert(0, '.'); from src.api import aggregate_tags, TagRequest; print(aggregate_tags(TagRequest(tags=['a','b','c','d','e'])).tags_csv)"

# Test 2
$env:PYTHONHASHSEED="1"
python -c "import sys; sys.path.insert(0, '.'); from src.api import aggregate_tags, TagRequest; print(aggregate_tags(TagRequest(tags=['a','b','c','d','e'])).tags_csv)"

# Test 3
$env:PYTHONHASHSEED="42"
python -c "import sys; sys.path.insert(0, '.'); from src.api import aggregate_tags, TagRequest; print(aggregate_tags(TagRequest(tags=['a','b','c','d','e'])).tags_csv)"
```

## Expected Test Results

- ✅ `test_deduplication_works_correctly` - **Should pass**
- ✅ `test_health_endpoint` - **Should pass**
- ❌ `test_identical_requests_produce_identical_output` - **Should fail**
- ❌ `test_repeated_calls_maintain_consistent_snapshot` - **May fail**
- ❌ `test_cross_process_consistency` - **May fail**
- ❌ `test_multiple_process_instances_produce_different_results` - **Should fail**

## Quick Bug Verification

Simplest verification method:

```powershell
cd c:\BugBash\issue_project
pip install -r requirements.txt
pytest tests/test_api.py::TestTagAggregation::test_identical_requests_produce_identical_output -v
```

If the test fails and shows different `tags_csv` orders, the bug has been reproduced.
