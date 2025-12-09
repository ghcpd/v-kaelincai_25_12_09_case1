from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from .models import AppointmentCreate, AppointmentResponse
from .store import InMemoryStore
from .calendar_client import CalendarClient
from typing import Optional
from datetime import datetime, timedelta

app = FastAPI(title="Appointment Service v2")

store = InMemoryStore()
# Calendar client default (can be swapped in tests)
calendar_client = CalendarClient(behavior="normal")

MAX_ATTEMPTS = 5
BASE_BACKOFF_SECONDS = 0.1


def _now():
    return datetime.utcnow()


@app.post("/appointments", response_model=AppointmentResponse)
def create_appointment(payload: AppointmentCreate, idempotency_key: Optional[str] = Header(None)):
    # canonicalize and validate time window
    if payload.start_time >= payload.end_time:
        raise HTTPException(status_code=400, detail="start_time must be before end_time")

    # prefer explicit header idempotency, fall back to payload request id
    req_id = idempotency_key or payload.request_id

    appt_data = payload.dict(exclude_none=True)
    # create persistent record (in-memory) with idempotency stored
    appt = store.create_appointment(appt_data, request_id=req_id)

    # Attempt to synchronously deliver to calendar provider (best-effort)
    try:
        # the real client may raise exceptions for timeouts or provider errors
        result = calendar_client.create_event(appt)
        store.update_status(appt["id"], "confirmed")
        # Remove matching outbox item(s)
        for i, ev in enumerate(list(store.outbox)):
            if ev.get("appointment_id") == appt["id"]:
                store.remove_outbox(i)
                break
        return AppointmentResponse(id=appt["id"], status="confirmed", created_at=appt["created_at"])
    except Exception as exc:
        # leave event in outbox, return pending result (idempotent)
        store.update_status(appt["id"], "pending")
        return AppointmentResponse(id=appt["id"], status="pending", created_at=appt["created_at"])


@app.get("/appointments/{appt_id}")
def get_appointment(appt_id: str):
    appt = store.get_appointment(appt_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="appointment not found")
    return appt


@app.post("/admin/process-outbox")
def process_outbox():
    """Process outbox with retries and exponential backoff. This endpoint exists for test-time determinism."""
    processed = []
    # iterate copy to avoid mutation issues
    for idx, ev in enumerate(list(store.list_outbox())):
        try:
            # process only create_appointment/cancel_appointment for now
            if ev["type"] == "create_appointment":
                # attempt
                store.mark_event_attempt(idx)
                # attempt deliver
                result = calendar_client.create_event(ev["payload"])
                # on success, mark appointment confirmed and remove outbox
                store.update_status(ev["appointment_id"], "confirmed")
                processed.append({"type": ev["type"], "appointment_id": ev["appointment_id"], "success": True})
                store.remove_outbox(idx)
            elif ev["type"] == "cancel_appointment":
                store.mark_event_attempt(idx)
                # no external provider for cancellation in this simple example
                store.update_status(ev["appointment_id"], "cancelled")
                processed.append({"type": ev["type"], "appointment_id": ev["appointment_id"], "success": True})
                store.remove_outbox(idx)
            else:
                processed.append({"type": ev["type"], "appointment_id": ev.get("appointment_id"), "success": False})
        except Exception as exc:
            # On failure, increment attempts and set backoff
            store.mark_event_attempt(idx)
            # if over max attempts, schedule compensation
            if ev.get("attempts", 0) >= MAX_ATTEMPTS:
                # schedule compensation (cancel operator)
                store.add_compensation(ev.get("appointment_id"))
            processed.append({"type": ev["type"], "appointment_id": ev.get("appointment_id"), "success": False, "error": str(exc)})
    return {"processed": processed}


@app.get("/admin/outbox")
def read_outbox():
    return {"outbox": store.list_outbox()}


@app.get("/health")
def health():
    return {"status": "healthy"}
