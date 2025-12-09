# Tag Aggregation Service v2 - Greenfield Replacement

## 🎯 Project Overview

This is a **greenfield replacement** of the legacy tag aggregation service (`issue_project`), designed to eliminate non-deterministic output issues while maintaining backward compatibility.

**Key Improvements:**
- ✅ **Deterministic Output**: Same input always produces same output (fixed via sorted deduplication)
- ✅ **Idempotent**: Safe to call multiple times with identical input
- ✅ **Process-Independent**: Works across different PYTHONHASHSEED values
- ✅ **Comprehensive Validation**: Input constraints (max 1000 tags, max 100 chars/tag)
- ✅ **Structured Logging**: JSON logs with request IDs for tracing
- ✅ **Metrics Instrumentation**: Prometheus metrics for observability
- ✅ **Production-Ready**: Health checks, error handling, performance optimized

## 📊 Quick Start

### Prerequisites
- Python 3.9+
- pip

### 1. Install Dependencies

```powershell
# Install runtime dependencies
pip install -r requirements.txt

# Or install dev dependencies (includes testing tools)
pip install -r requirements-dev.txt
```

### 2. Run Tests

```powershell
# Run all tests
pytest tests/ -v

# Run specific test suites
pytest tests/test_api_v2.py -v          # Unit tests
pytest tests/test_integration.py -v     # Integration tests
pytest tests/test_performance.py -v     # Performance tests

# Run with coverage
pytest tests/ --cov=src --cov-report=html
```

### 3. Start the Service

```powershell
# Start with uvicorn
uvicorn src.api_v2:app --reload --host 127.0.0.1 --port 8000

# Or with custom settings
uvicorn src.api_v2:app --host 0.0.0.0 --port 8000 --workers 4
```

### 4. Test the API

```powershell
# Using curl
curl -X POST http://localhost:8000/api/v2/tags `
  -H "Content-Type: application/json" `
  -d '{"tags": ["python", "fastapi", "testing"]}'

# Using PowerShell Invoke-RestMethod
$response = Invoke-RestMethod -Uri "http://localhost:8000/api/v2/tags" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"tags": ["python", "fastapi", "testing"]}'
$response
```

## 📁 Project Structure

```
Claude-haiku-4.5/
├── README.md                    # This file
├── ANALYSIS_REPORT.md           # Comprehensive system analysis
├── ROLLOUT_STRATEGY.md          # Migration guide
├── requirements.txt             # Runtime dependencies
├── requirements-dev.txt         # Development dependencies
│
├── src/                         # Source code
│   ├── __init__.py
│   ├── api_v2.py               # FastAPI application
│   ├── processor.py            # Core tag processing logic
│   ├── models.py               # Pydantic data models
│   ├── logging_config.py       # Structured logging setup
│   ├── metrics.py              # Prometheus metrics
│   └── middleware.py           # Request ID, logging middleware
│
├── tests/                       # Comprehensive test suite
│   ├── __init__.py
│   ├── test_api_v2.py          # Unit tests
│   ├── test_integration.py     # Cross-process idempotency tests
│   └── test_performance.py     # Load and performance tests
│
├── data/                        # Test data
│   ├── test_data.json          # Canonical test cases
│   └── expected_v2_outputs.json # Expected outputs
│
├── scripts/                     # Automation scripts
│   ├── run_tests.ps1           # Run all tests
│   ├── run_v1_baseline.ps1     # Collect legacy metrics
│   ├── run_comparison.ps1      # Compare v1 vs v2
│   └── deploy_canary.ps1       # Canary deployment
│
└── results/                     # Test results (generated)
    ├── results_v2.json
    └── comparison_report.md
```

## 🔧 API Endpoints

### POST /api/v2/tags
**Main endpoint for tag aggregation**

**Request:**
```json
{
  "tags": ["python", "fastapi", "testing"],
  "options": {
    "sort_order": "asc",
    "case_sensitive": true,
    "dedupe_mode": "exact"
  }
}
```

**Response (200 OK):**
```json
{
  "tags_csv": "fastapi,python,testing",
  "unique_count": 3,
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "processing_time_ms": 1.23
}
```

**Response (400 Validation Error):**
```json
{
  "error": "validation_error",
  "message": "tags list exceeds maximum length of 1000",
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "details": {
    "field": "tags",
    "constraint": "max_length",
    "value": "1001"
  }
}
```

### GET /health
**Health check endpoint**

**Response:**
```json
{
  "status": "healthy",
  "version": "2.0.0",
  "uptime_seconds": 3600.5
}
```

### GET /metrics
**Prometheus metrics endpoint**

Returns metrics in Prometheus format:
- `api_requests_total` - Total requests by endpoint/status
- `api_request_duration_seconds` - Request latency histogram
- `unique_tags_count` - Distribution of unique tag counts
- `processing_time_ms` - Processing time distribution

### GET /api/v2/docs
**Interactive API documentation (Swagger UI)**

### POST /aggregate-tags (DEPRECATED)
**Legacy v1 endpoint for backward compatibility**

## 🧪 Testing

### Test Categories

#### 1. Unit Tests (`test_api_v2.py`)
- Basic functionality (deduplication, sorting)
- Idempotency validation
- Input validation
- Response headers
- Error handling

#### 2. Integration Tests (`test_integration.py`)
- **Critical**: Cross-process consistency (different PYTHONHASHSEED)
- Concurrent request handling
- Idempotency guarantees

#### 3. Performance Tests (`test_performance.py`)
- Latency benchmarks (P50/P95/P99)
- Load testing (1000 RPS)
- Memory efficiency
- Scalability validation

### Running Tests

```powershell
# All tests
pytest tests/ -v

# Specific test class
pytest tests/test_api_v2.py::TestIdempotency -v

# With coverage
pytest tests/ --cov=src --cov-report=term --cov-report=html

# Parallel execution (faster)
pytest tests/ -n auto

# Exclude slow tests
pytest tests/ -m "not slow"
```

### Test Results Interpretation

**Expected Results:**
- ✅ All idempotency tests pass (v1 failed these)
- ✅ Cross-process consistency tests pass
- ✅ P95 latency < 50ms
- ✅ Zero validation bypasses
- ✅ 100% test coverage on critical paths

## 🚀 Deployment

### Local Development
```powershell
uvicorn src.api_v2:app --reload --port 8000
```

### Production (Docker)
```powershell
# Build image
docker build -t tag-service:v2 .

# Run container
docker run -p 8000:8000 tag-service:v2
```

### Kubernetes
```powershell
# Apply manifests
kubectl apply -f k8s/

# Check deployment
kubectl get pods -l app=tag-service

# View logs
kubectl logs -f deployment/tag-service
```

## 📊 Monitoring

### Metrics to Watch

1. **Golden Signals:**
   - Latency: P50, P95, P99 (`api_request_duration_seconds`)
   - Traffic: Requests per second (`api_requests_total`)
   - Errors: 4xx/5xx rates
   - Saturation: CPU/memory usage

2. **Business Metrics:**
   - Average unique tags per request
   - Deduplication ratio
   - Validation error rates

### Dashboards

Access Grafana dashboard at: `http://grafana:3000/d/tag-service`

Key panels:
- Request rate and latency
- Error rates by type
- Tag processing distribution
- System resource usage

### Alerts

Configured alerts:
- Error rate > 1% for 5 minutes
- P95 latency > 100ms for 5 minutes
- Service unavailable (health check fails)

## 🔄 Migration from v1

See `ROLLOUT_STRATEGY.md` for detailed migration plan.

**Summary:**
1. **Week 1-2**: Shadow traffic (v2 logs but doesn't respond)
2. **Week 3**: Canary deployment (5% traffic to v2)
3. **Week 4-6**: Gradual rollout (20% → 50% → 80%)
4. **Week 7**: Full cutover (100% v2)

**Rollback:**
- Automated rollback if error rate > 1%
- Manual rollback via load balancer weights
- Rollback time: < 1 minute

## 🐛 Known Issues & Limitations

### Current Limitations
1. **No caching**: Each request reprocesses tags (future enhancement)
2. **In-memory only**: No persistence (by design, stateless service)
3. **No rate limiting**: Relies on API gateway (recommended)

### Future Enhancements
- Response caching (by input hash)
- Batch processing endpoint
- Custom sort functions
- Tag normalization options

## 🔧 Configuration

### Environment Variables

```powershell
# Logging
$env:LOG_LEVEL="INFO"          # DEBUG, INFO, WARNING, ERROR

# Service
$env:PORT="8000"
$env:HOST="0.0.0.0"
$env:WORKERS="4"

# Metrics
$env:METRICS_ENABLED="true"
```

### Validation Limits

Default limits (configurable in `models.py`):
- **Max tags per request**: 1000
- **Max tag length**: 100 characters
- **Min tags per request**: 0 (empty list allowed)

## 📚 Additional Documentation

- **ANALYSIS_REPORT.md** - Complete system analysis, root cause investigation
- **ROLLOUT_STRATEGY.md** - Migration strategy, canary deployment guide
- **ARCHITECTURE.md** - System architecture, design decisions
- **/api/v2/docs** - Interactive API documentation

## 🤝 Contributing

### Code Style
```powershell
# Format code
black src/ tests/

# Type checking
mypy src/

# Linting
pylint src/
```

### Testing Guidelines
1. All new features require tests
2. Maintain > 90% code coverage
3. Include performance tests for critical paths
4. Validate idempotency for any output changes

## 📞 Support

- **Documentation**: `/api/v2/docs`
- **Metrics**: `/metrics`
- **Health**: `/health`
- **Issues**: Contact architecture team

## 📄 License

Internal use only - Company proprietary

---

**Version**: 2.0.0  
**Last Updated**: December 9, 2025  
**Status**: ✅ Production-Ready
