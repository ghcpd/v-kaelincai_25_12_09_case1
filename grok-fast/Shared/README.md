# Greenfield Appointment Booking System - Analysis & Design

## How to Run/Interpret

### Quick Start
1. **Setup**: Run `./run_all.sh` from the Shared directory
2. **Individual Systems**:
   - Legacy: `cd ../issue_project && pip install -r requirements.txt && pytest tests/ -v`
   - Greenfield: `cd ../grok-fast && ./setup.sh && ./run_tests.sh`

### Interpreting Results
- **Legacy System**: Expect 4/8 tests to fail due to non-determinism
- **Greenfield System**: All 6 tests should pass with resilience assertions
- **Comparison Report**: See `compare_report.md` for migration guidance

### Limits & Rollout Strategy
- **Limits**: Greenfield system assumes PostgreSQL, external calendar service
- **Rollout**: Blue-green deployment with 10% traffic cutover, full rollback capability
- **Monitoring**: Structured logging with request IDs, metrics collection

### Troubleshooting
- If tests fail: Check `logs/` directories for detailed error logs
- Network issues: Verify mock services are running
- Performance: Adjust timeout values in configuration

---

## 3.1 Clarification & Data Collection

### Missing Data & Assumptions
- **Business Requirements**: Legacy system is tag aggregation; new system assumes appointment booking with calendar integration. Missing: Specific business rules (e.g., appointment types, duration constraints, cancellation policies).
- **User Management**: No user authentication/authorization in legacy; assuming new system needs user accounts, roles (customer/provider).
- **Calendar Integration**: Legacy has no external dependencies; assuming integration with calendar providers (Google Calendar, Outlook).
- **Data Persistence**: Legacy is stateless; new system requires database for appointments, availability, user data.
- **Scalability**: Legacy is single-instance; assuming multi-instance deployment with load balancing.
- **Compliance**: No mention of data privacy (GDPR, HIPAA); assuming PII handling required.
- **Monitoring/Observability**: Legacy has no logging/metrics; new system needs structured logging, metrics, tracing.

### Collection Checklist
- [x] Codebase: Analyzed legacy tag aggregation service
- [ ] Logs: Request logs, error logs from production
- [ ] Traffic Patterns: API call volumes, peak times, geographic distribution
- [ ] Database Snapshots: If legacy had persistence (none currently)
- [ ] User Interviews: Business stakeholders on appointment workflows
- [ ] Integration Specs: Calendar API documentation, authentication protocols
- [ ] Performance Benchmarks: Current system latency, throughput metrics
- [ ] Security Audit: Vulnerability assessment of legacy system

## 3.2 Background Reconstruction (Model Output)

### Legacy Business Context
From visible assets, the legacy system appears to be a content tagging service for aggregating and deduplicating tags, likely used in content management systems, e-commerce product categorization, or blog/article tagging. The service receives a list of tags, removes duplicates, and returns a comma-separated string.

### Core Flows
1. **Input Validation**: Accept JSON payload with `tags` array
2. **Deduplication**: Convert to set to remove duplicates
3. **Output Formatting**: Join unique tags with commas
4. **Response**: Return CSV string and count

### Boundaries
- **System Boundary**: Single FastAPI service, no external dependencies
- **Data Boundary**: Stateless, no persistence
- **User Boundary**: No authentication, public API

### Dependencies
- **Runtime**: Python 3.x, FastAPI, Pydantic
- **Testing**: pytest, httpx
- **Deployment**: Uvicorn server

### Uncertainties
- **Use Case**: Why tag aggregation? Is it for SEO, search indexing, or content classification?
- **Scale**: How many requests per second? Data volume?
- **Downstream Consumers**: Who uses the CSV output? How sensitive to ordering?
- **SLA Requirements**: Any performance or availability guarantees?

### Inference for Appointment System
Translating to appointment booking: Similar to tag aggregation, appointment scheduling requires deterministic output (confirmed slots), deduplication (prevent double-booking), and consistent ordering (chronological availability). The legacy's non-determinism bug highlights the need for stable, predictable APIs in booking systems.

## 3.3 Current-State Scan & Root-Cause Analysis

### Issues by Category

| Category | Symptom | Likely Root Cause | Evidence / Needed Evidence |
|----------|---------|-------------------|---------------------------|
| **Functionality** | Non-deterministic CSV output order | Python set iteration order instability | `src/api.py:34-37` uses `set()` then `",".join(unique_tags)` |
| **Performance** | N/A - Simple operation | N/A | No performance bottlenecks identified |
| **Reliability** | Inconsistent responses across requests/processes | PYTHONHASHSEED randomization | Tests fail with different hash seeds (see `test_integration.py`) |
| **Security** | No authentication/authorization | Stateless design assumption | No user context or access control |
| **Maintainability** | Simple codebase but critical bug | Lack of deterministic data structures | Code is readable but has fundamental flaw |
| **Cost** | N/A - Minimal resource usage | N/A | Single-threaded, no persistence |

### High-Priority Issues Analysis

#### Issue 1: Non-Deterministic Output (Critical)
**Hypothesis Chain:**
1. Python sets use hash-based ordering
2. Hash function includes randomization for security
3. PYTHONHASHSEED varies per process
4. Same input → Different hash → Different iteration order

**Validation Methods:**
- Run tests with fixed PYTHONHASHSEED=0 vs PYTHONHASHSEED=1
- Observe output variation in `test_api.py::test_identical_requests_produce_identical_output`

**Fix Path:**
- Replace `set()` with `sorted(set())` for deterministic ordering
- Use `collections.OrderedDict` or `dict.fromkeys()` to preserve input order

#### Issue 2: No Idempotency (Medium)
**Hypothesis Chain:**
1. No request deduplication mechanism
2. Multiple identical requests processed separately
3. Could lead to duplicate processing if stateful

**Validation Methods:**
- Send identical requests concurrently
- Check for duplicate side effects (none currently, but would be issue with DB)

**Fix Path:**
- Implement idempotency keys
- Store processed request IDs

#### Issue 3: No Error Handling/Retry (Medium)
**Hypothesis Chain:**
1. No timeout handling for operations
2. No retry logic for transient failures
3. Single point of failure

**Validation Methods:**
- Simulate network timeouts
- Check service behavior under load

**Fix Path:**
- Add timeout configurations
- Implement exponential backoff retry
- Add circuit breaker pattern

### Translation to Appointment System Risks
- **Double Booking**: Equivalent to duplicate tags - need deduplication with locks
- **Race Conditions**: Multiple users booking same slot simultaneously
- **Inconsistent Availability**: Non-deterministic calendar responses
- **Failed Confirmations**: No retry/compensation for booking failures

## 3.4 New System Design (Greenfield Replacement)

### Target State
A scalable, reliable appointment booking system with:
- **Deterministic Responses**: Consistent output ordering and behavior
- **Idempotent Operations**: Safe retry of booking requests
- **Fault Tolerance**: Retry, timeout, circuit breaker patterns
- **Transactional Integrity**: Saga pattern for multi-step bookings
- **Event-Driven Architecture**: Async processing with compensation

### Service Decomposition
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   API Gateway   │────│ Appointment     │────│   Calendar      │
│                 │    │   Service       │    │   Service       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
                    ┌─────────────────┐
                    │   Database      │
                    │   (PostgreSQL)  │
                    └─────────────────┘
```

- **API Gateway**: Request routing, authentication, rate limiting
- **Appointment Service**: Core booking logic, availability checking
- **Calendar Service**: External calendar integration (Google/Outlook)
- **Database**: Persistent storage with optimistic locking

### Unified State Machine
```
INIT ──→ REQUESTED ──→ CONFIRMED ──→ COMPLETED
   │         │             │             │
   │         │             │             └─→ CANCELLED
   │         │             └─→ FAILED
   │         └─→ REJECTED (no availability)
   └─→ TIMEOUT
```

### Resilience Patterns
- **Idempotency**: UUID-based request IDs, stored in database
- **Retry + Backoff**: Exponential backoff for transient failures (HTTP 5xx, timeouts)
- **Timeout**: 30s for external calls, 10s for DB operations
- **Circuit Breaker**: Open after 5 consecutive failures, half-open after 60s
- **Compensation (Saga)**: Reverse operations on failure (cancel reservation, refund payment)

### Architecture & Data Flow

#### High-Level Architecture
```
Client Request
      ↓
[API Gateway] ── Auth/Rate Limit ──→ [Appointment Service]
      ↓                                       ↓
[Load Balancer] ←── Circuit Breaker ──── [Calendar Service]
      ↓                                       ↓
[Response] ←── Retry/Timeout ←───────── [Database]
```

#### Key Interfaces & Schemas

**Appointment Booking Request:**
```json
{
  "request_id": "uuid-v4",  // Idempotency key
  "user_id": "string",      // Required, min:1 max:100
  "provider_id": "string",  // Required
  "service_type": "string", // Required, enum: ["consultation", "followup", "emergency"]
  "start_time": "ISO8601",  // Required, future date only
  "duration_minutes": 30,   // Required, min:15 max:480
  "notes": "string"         // Optional, max:500
}
```

**Appointment Response:**
```json
{
  "appointment_id": "uuid-v4",
  "status": "confirmed",    // enum: requested|confirmed|completed|cancelled|failed
  "start_time": "ISO8601",
  "end_time": "ISO8601",
  "calendar_event_id": "string",
  "retry_count": 0,
  "created_at": "ISO8601",
  "updated_at": "ISO8601"
}
```

**Validation Rules:**
- `request_id`: Must be unique per user, prevents duplicate bookings
- `start_time`: Must be in business hours (9AM-5PM), weekdays only
- `duration_minutes`: Must be multiple of 15, within provider's availability
- All string fields: Trimmed, no special characters except notes

#### Migration & Parallel Run
Since this is greenfield, no migration needed. For future upgrades:

**Read/Write Cutover:**
1. Deploy new system alongside legacy
2. Route reads to both systems for validation
3. Switch writes to new system
4. Monitor for discrepancies
5. Full cutover after confidence interval

**Rollback Paths:**
- Feature flags to disable new features
- Database backups before migration
- Circuit breaker to fall back to legacy if issues detected

## 3.5 Testing & Acceptance (Dynamically Generated)

### Integration Test Cases

#### Test 1: Idempotent Booking
**Target Issue:** Double booking prevention  
**Preconditions/Data:** User authenticated, slot available  
**Steps:**
1. Send booking request with request_id "test-123"
2. Send identical request with same request_id
3. Send request with different request_id for same slot  
**Expected Outcome:** First two requests succeed with same appointment_id, third fails with conflict  
**Observability:** Logs show "Idempotent request detected", metrics show retry_count=0

#### Test 2: Retry with Backoff
**Target Issue:** Transient failures  
**Preconditions/Data:** Calendar service mocked to fail 2 times then succeed  
**Steps:**
1. Submit booking request
2. Observe retry attempts with increasing delays  
**Expected Outcome:** Booking succeeds after 3 attempts (initial + 2 retries)  
**Observability:** Logs show "Retry attempt 1/2", metrics show retry_count=2, total latency ~7s

#### Test 3: Timeout Propagation
**Target Issue:** Hanging requests  
**Preconditions/Data:** Calendar service mocked with 35s delay  
**Steps:**
1. Submit booking request with 30s timeout  
**Expected Outcome:** Request fails with timeout error, no booking created  
**Observability:** Logs show "Operation timed out", circuit breaker opens

#### Test 4: Circuit Breaker Activation
**Target Issue:** Cascading failures  
**Preconditions/Data:** Calendar service fails 5 consecutive times  
**Steps:**
1. Send 5 booking requests
2. Send 6th request  
**Expected Outcome:** First 5 fail, 6th fails fast with circuit open  
**Observability:** Metrics show circuit_breaker_state="open", failure_rate=100%

#### Test 5: Saga Compensation
**Target Issue:** Partial failures  
**Preconditions/Data:** DB commit succeeds, calendar integration fails  
**Steps:**
1. Submit booking request
2. Observe compensation actions  
**Expected Outcome:** DB reservation rolled back, user notified of failure  
**Observability:** Logs show "Compensation: Deleting reservation", event published

#### Test 6: Healthy Path
**Target Issue:** Normal operation  
**Preconditions/Data:** All services healthy, slot available  
**Steps:**
1. Submit valid booking request  
**Expected Outcome:** Appointment confirmed, calendar event created  
**Observability:** Logs show clean flow, metrics show success_rate=100%

### Acceptance Criteria
**Given-When-Then Format:**
- **Given** a user attempts to book an available appointment slot
- **When** the booking request is submitted with a unique request_id
- **Then** the appointment is confirmed and appears in the calendar

**Quantified SLO/SLA:**
- **Availability:** 99.9% uptime
- **Latency:** P95 < 2s for booking requests
- **Success Rate:** > 99% for valid requests
- **Idempotency:** 100% duplicate request handling
- **Data Consistency:** Zero double-bookings

### Structured Logging Schema
```json
{
  "timestamp": "ISO8601",
  "level": "INFO|WARN|ERROR",
  "request_id": "uuid-v4",
  "user_id": "masked-uuid",  // PII masked
  "operation": "book_appointment",
  "status": "success|failure",
  "duration_ms": 1500,
  "retry_count": 0,
  "error_code": null,
  "calendar_response": "masked-json",  // Sensitive data masked
  "db_state": "reservation_created"
}
```

### One-Click Test Fixture
**Command:** `./run_tests.sh`  
**Output:** Pass/fail summary, success rate, retry counts, idempotency assertions  
**Example Output:**
```
Test Results: 6/6 PASSED
Success Rate: 100%
Average Latency: 450ms
Retry Events: 2 (expected)
Idempotency Violations: 0
Circuit Breaker Trips: 1 (expected)
```