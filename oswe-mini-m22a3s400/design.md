1. Clarifications & Missing Data

Missing data / assumptions:
- production traffic patterns (QPS, peak) - ASSUME low-moderate (<=200rps)
- data model and DB size - ASSUME relational DB (Postgres)
- external dependencies: calendar provider, notification service
- encryption: assume TLS for comms, data-at-rest encrypted by DB

Collection checklist:
- Code: repository, deployment artifacts, CI/CD
- Logs: structured logs, sampling, error traces
- Traffic: p50/p95 latency, QPS, failure rates
- DB snapshots: schema, size, indexes
- Monitoring: metrics & dashboards, alert rules
- Integrations: external API contracts and SLA


2. Background reconstruction

Inferred business context:
- Appointment booking system for patients, external calendar provider finalizes booking
- Core flow: reserve slot -> call calendar provider -> confirm -> notify patient
- Likely flows: create, update, cancel, confirm, notify

Boundaries & dependencies:
- Persistence layer (DB)
- External calendar provider
- Notification system (SMS/Email)
- User-facing API & admin UI

Uncertainties:
- Idempotency keys presence in requests
- Multi-tenant constraints

3. Current-State Scan & Root-Cause

Category | Symptom | Likely Root Cause | Evidence / Needed Evidence
Functionality | Duplicate bookings | Missing idempotency or race control | need request logs, duplication frequency
Performance | High p95 latency on confirmation | External dependency blocking synchronous path | p95 latency metrics, traces
Reliability | Partial failures leave PENDING state | No compensation/saga/outbox | DB state snapshots showing orphans
Security | Missing audit trail for requests | No structured logging with request ID | log samples
Maintainability | Monolith with mixed concerns | Monolithic codebase, little separation | repo structure
Cost | Inefficient retries hitting provider | Blind retry policy and high retry counts | external provider bills/metrics

High-priority issue: orphaned PENDING state
Hypothesis chain: synchronous confirm -> provider timeout -> no compensation -> PENDING remains
Validation: reproduce with simulating timeout -> inspect DB state
Fix path: adopt outbox + Saga or async confirm w/ compensation; ensure idempotency

4. New System Design (Greenfield)

Goals:
- Resilient: idempotent endpoints, retries, timeouts, circuit breakers
- Consistent: eventual consistency via outbox and Saga compensation
- Observable: structured logs, metrics, traces

Service decomposition:
- api-gateway (ingest) -> appointment-service (core) -> outbox-worker -> external-adapter -> notification-service
- Shared components: idempotency-store (Redis), metrics, tracing

Unified state machine:
- CREATED -> RESERVED -> CONFIRMING -> CONFIRMED | FAILED -> CANCELLED
- Use idempotency key per client request

Idempotency/retry/timeouts:
- Api receives idempotency_key; writes initial state; returns 202 Accepted
- appointment-service writes to DB and outbox in same DB transaction
- outbox-worker reads events and calls external-adapter with retry/backoff; uses circuit breaker on failures

Compensation (Saga/outbox):
- If confirm fails after retries, mark event FAILED and run compensation (release slot)
- Use outbox to ensure at-least-once delivery and idempotent external calls

Architecture ASCII:

Client -> API Gateway -> Appointment Service -> DB + Outbox
                                     |-> Outbox Worker -> External Adapter -> Calendar Provider
                                                  |-> Notification Service

Key interfaces / Schema (JSON example):

POST /appointments
{
  "request_id": "uuid",
  "idempotency_key": "string",
  "patient_id": "string",
  "slot": "ISO8601",
  "metadata": {}
}

Constraints:
- idempotency_key: 1-256 chars
- slot: ISO8601 UTC
- patient_id: not null

Migration & parallel run:
- Shadow traffic: run v2 in parallel, compare results
- Dual-write: write to legacy + v2 outbox; reconcile daily
- Cutover: after 2 weeks and success >99.9% in shadow, flip read traffic, then write
- Rollback: disable v2 via feature flag and resume legacy

5. Testing & Acceptance

Repeatable integration tests (examples):
- idempotency: double POST with same key -> single appointment created
- retry/backoff: external transient failures then success -> appointment CONFIRMED, metrics show retries
- timeout & circuit breaker: sustained timeouts -> circuit opens; subsequent attempts fail fast
- compensation/Saga: partial failure during confirm -> appointment CANCELLED and resources released
- outbox/reconciliation: outbox delivered eventually across worker restarts

Accept criteria (sample):
Given API receives create with idempotency_key X
When external provider transiently fails then recovers
Then appointment should be CONFIRMED within 30s and retry count <= 5

SLOs
- P99 end-to-end success within 30s
- Idempotent guarantee within 99.99% (same idempotency => same final outcome)

Observability & Logging
- Structured logs with appointment_id and request_id
- Mask sensitive fields (SSN, tokens)
- Emit metrics: retries, failures, circuit_open

One-click fixture
- run_all.sh executes tests and produces results/aggregated_metrics.json

