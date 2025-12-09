# Appointment Service — v2 (Greenfield Replacement)

This is a minimal greenfield replacement skeleton for an Appointment Management Service designed for determinism, idempotency, retries, timeouts, circuit-breakers, and Saga/outbox compensation patterns.

Run tests:

```powershell
# Create virtualenv and install
pip install -r requirements.txt

# Run tests
pytest -q
```

This repo contains:
- src/ — API and runtime code
- mocks/ — stubbed external calendar provider behaviors
- data/ — canonical test payloads
- tests/ — integration tests covering idempotency, retries, timeout/circuit-breaker, saga/outbox, reconciliation
- run_tests.sh — run all tests and collect results

Design notes: service is intentionally minimal and in-memory for easy testing. Use this as a scaffold to integrate real persistence and external systems.
