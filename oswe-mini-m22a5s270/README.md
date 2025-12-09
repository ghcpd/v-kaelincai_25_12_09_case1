# Appointment Service v2 - Greenfield Replacement

This repo contains a minimal appointment service demonstrating a replaceable architecture: idempotency, outbox, retry/backoff, circuit-breaker, and compensation.

Quick start (Windows PowerShell):

# Install deps
pip install -r requirements.txt

# Run tests
./run_tests.ps1

# Or run all
./run_all.sh

Project layout:
- src/: service code
- mocks/: external system mocks
- tests/: integration tests derived from crash points
- data/: canonical test cases
- logs/, results/: artifacts
