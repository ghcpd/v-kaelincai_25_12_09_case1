from fastapi.testclient import TestClient
from src.app import app, store, calendar_client
from src.calendar_client import CalendarClient
import pytest
import json
from datetime import datetime

client = TestClient(app)


def load_case(case_name):
    import pathlib, json
    d = pathlib.Path(__file__).parents[1] / "data" / "test_data.json"
    data = json.loads(d.read_text())
    for case in data:
        if case["case"] == case_name:
            return case["payload"]
    return None


def test_idempotent_create_same_key_returns_same_resource():
    payload = load_case("idempotency_test")
    # Force the calendar client to be flaky (so initial sync may fail but outbox will persist)
    calendar_client.behavior = "normal"

    headers = {"Idempotency-Key": "test-key-123"}
    r1 = client.post("/appointments", json=payload, headers=headers)
    assert r1.status_code == 200
    data1 = r1.json()

    r2 = client.post("/appointments", json=payload, headers=headers)
    assert r2.status_code == 200
    data2 = r2.json()

    assert data1["id"] == data2["id"]
    # ensure no duplicate outbox items
    outbox = client.get("/admin/outbox").json()["outbox"]
    assert len(outbox) == 0


def test_retry_with_backoff_and_flaky_provider():
    payload = load_case("idempotency_test")
    # Make provider flaky so first attempt fails but second succeeds
    calendar_client.behavior = "flaky"

    headers = {"Idempotency-Key": "flaky-key-1"}
    r = client.post("/appointments", json=payload, headers=headers)
    assert r.status_code == 200
    res = r.json()
    appt_id = res["id"]

    # At first the appointment may be pending and outbox should have an event
    out1 = client.get("/admin/outbox").json()["outbox"]
    assert any(e["appointment_id"] == appt_id for e in out1)

    # Process outbox - first attempt fails, second will succeed
    p1 = client.post("/admin/process-outbox")
    # Still in outbox (first attempt failed) or processed
    p2 = client.post("/admin/process-outbox")

    appt = client.get(f"/appointments/{appt_id}").json()
    assert appt["status"] == "confirmed"


def test_timeout_and_compensation_after_retries():
    payload = load_case("compensation_test")
    # Provider always fails
    calendar_client.behavior = "fail"

    headers = {"Idempotency-Key": "comp-key"}
    r = client.post("/appointments", json=payload, headers=headers)
    assert r.status_code == 200
    appt_id = r.json()["id"]

    # Process outbox many times to exhaust attempts and produce compensation
    for _ in range(6):
        client.post("/admin/process-outbox")

    # Outbox should contain a compensation event (cancel_appointment)
    outbox = client.get("/admin/outbox").json()["outbox"]
    assert any(e["type"] == "cancel_appointment" and e["appointment_id"] == appt_id for e in outbox)

    # Process outbox again to process compensation
    client.post("/admin/process-outbox")
    appt = client.get(f"/appointments/{appt_id}").json()
    assert appt["status"] == "cancelled"


def test_audit_reconciliation_replays_outbox_events(monkeypatch):
    payload = load_case("idempotency_test")
    # Mark provider as failing for first create, then normal for reconciliation
    calendar_client.behavior = "fail"

    headers = {"Idempotency-Key": "recon-key"}
    r = client.post("/appointments", json=payload, headers=headers)
    appt_id = r.json()["id"]

    # initial processing attempts
    client.post("/admin/process-outbox")

    # Now switch provider to normal and run reconciliation (process-outbox)
    calendar_client.behavior = "normal"
    client.post("/admin/process-outbox")

    appt = client.get(f"/appointments/{appt_id}").json()
    assert appt["status"] == "confirmed"


def test_health_endpoint_ok():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"
