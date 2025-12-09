# Compare Report

This file will contain results comparing pre-change and post-change behavior (determinism, latency, failures).

Metrics of interest:
- Success rate
- Retry counts
- Idempotency violations
- P50/P95 processing latency

Rollout guidance: start with shadow traffic, compare results, then gradual cutover.
