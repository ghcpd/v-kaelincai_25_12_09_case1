Compare Report

This repository contains a minimal greenfield replacement design focusing on idempotency, retries, timeouts, circuit breaker, saga compensation and outbox pattern.

Key diffs vs legacy: (assumed)
- Legacy lacked idempotency and compensation
- Legacy had opaque errors and missing observability

Rollout guidance:
- Shadow traffic for 2 weeks
- Dual-write to outbox and legacy DB; reconcile daily
- Feature-flag write cutover after 99.9% success in shadow
