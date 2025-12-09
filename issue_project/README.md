# Tag Aggregation Service - Minimal Bug Reproduction Project

## 📋 Project Overview

This is a minimal Python FastAPI project demonstrating the **non-deterministic output issue** caused by unstable set iteration order.

### Scenario Description
- **Service**: Tag aggregation API without database
- **Input**: List of tags (JSON)
- **Processing**: Deduplicate and return comma-separated tag string
- **Issue**: Same input produces different output order across requests/processes

## 🗂️ Project Structure

```
issue_project/
├── src/
│   ├── __init__.py
│   └── api.py              # FastAPI service (with bug)
├── tests/
│   ├── __init__.py
│   ├── test_api.py         # Unit tests (will fail)
│   └── test_integration.py # Integration test (will fail)
├── data/
│   └── sample_request.json # Sample request data
├── requirements.txt        # Dependencies
├── README.md              # This file
└── KNOWN_ISSUE.md         # Issue details and fix approaches
```

## 🚀 Quick Start

### 1. Install Dependencies and Run Tests

```powershell
# Install dependencies
pip install -r requirements.txt

# Run tests (will see failures)
pytest tests/ -v
```

### 2. Start Service and Manual Testing

```powershell
# Start service
uvicorn src.api:app --reload

# Call multiple times from another terminal (observe output differences)
curl -X POST http://localhost:8000/aggregate-tags -H "Content-Type: application/json" -d @data/sample_request.json
```

### 3. Demonstrate Output Differences Across Processes

```powershell
# Run with different PYTHONHASHSEED (simulate different process instances)
$env:PYTHONHASHSEED=0; python -c "import sys; sys.path.insert(0, '.'); from src.api import aggregate_tags, TagRequest; r=TagRequest(tags=['a','b','c','d']); print(aggregate_tags(r).tags_csv)"

$env:PYTHONHASHSEED=1; python -c "import sys; sys.path.insert(0, '.'); from src.api import aggregate_tags, TagRequest; r=TagRequest(tags=['a','b','c','d']); print(aggregate_tags(r).tags_csv)"
```

## 🐛 Issue Description

### Issue Type
**Non-deterministic Output / Lack of Idempotency**

### Trigger Conditions
1. Multiple consecutive API calls with same input
2. Calls in multi-process/multi-instance environment (different PYTHONHASHSEED)
3. Running snapshot/contract tests

### Expected vs Actual
- **Expected**: Same input → Same output (idempotency)
- **Actual**: Same input → Different output order

### Location
- **File**: `src/api.py`
- **Function**: `aggregate_tags()`
- **Lines**: 32-36
- **Problematic Code**:
  ```python
  unique_tags = set(request.tags)  # Line 34
  tags_csv = ",".join(unique_tags)  # Line 37
  ```

### Root Cause
1. Python `set` iteration order is not guaranteed to be stable
2. `PYTHONHASHSEED` is randomized by default, causing different set iteration order across processes
3. Building string directly from set makes output depend on unstable iteration order

## 🧪 Test Description

### Tests That Will Fail
1. `test_identical_requests_produce_identical_output` - Tests consistency across multiple requests
2. `test_repeated_calls_maintain_consistent_snapshot` - Tests snapshot matching
3. `test_cross_process_consistency` - Tests cross-process consistency
4. `test_multiple_process_instances_produce_different_results` - Integration test

### Tests That Will Pass
1. `test_deduplication_works_correctly` - Deduplication logic itself is correct
2. `test_health_endpoint` - Health check endpoint

## 📊 Reproduction Data

Sample request in `data/sample_request.json`:
```json
{
    "tags": ["python", "fastapi", "testing", "bug", "set", "order"]
}
```

## 📝 Tech Stack
- Python 3.8+
- FastAPI 0.109.0
- Pytest 7.4.3
- Windows 11

## 🔗 Related Files
For detailed issue analysis and fix approaches, see [KNOWN_ISSUE.md](KNOWN_ISSUE.md)
