"""
In-memory store for appointments with simple idempotency and outbox.
Not suitable for production — serves as a test harness.
"""
from typing import Dict, Any, List
from datetime import datetime
import uuid

class InMemoryStore:
    def __init__(self):
        # appointments by id
        self.appointments: Dict[str, Dict[str, Any]] = {}
        # idempotency keys mapping to appointment id
        self.idempotency: Dict[str, str] = {}
        # outbox of events to be delivered to external systems
        self.outbox: List[Dict[str, Any]] = []

    def create_appointment(self, payload: Dict[str, Any], request_id: str | None = None) -> Dict[str, Any]:
        # handle idempotency
        if request_id is not None and request_id in self.idempotency:
            appt_id = self.idempotency[request_id]
            return self.appointments[appt_id]

        appt_id = str(uuid.uuid4())
        now = datetime.utcnow()
        appt = payload.copy()
        appt.update({
            "id": appt_id,
            "status": "pending",
            "created_at": now,
            "request_id": request_id,
        })
        self.appointments[appt_id] = appt
        if request_id is not None:
            self.idempotency[request_id] = appt_id

        # add outbox event so caller or async worker can deliver to calendar provider
        self.outbox.append({
            "type": "create_appointment",
            "appointment_id": appt_id,
            "payload": appt,
            "attempts": 0,
            "next_attempt_at": now
        })

        return appt

    def get_appointment(self, appt_id: str) -> Dict[str, Any] | None:
        return self.appointments.get(appt_id)

    def mark_event_attempt(self, event_index: int):
        self.outbox[event_index]["attempts"] += 1

    def remove_outbox(self, event_index: int):
        self.outbox.pop(event_index)

    def update_status(self, appt_id: str, status: str):
        if appt_id in self.appointments:
            self.appointments[appt_id]["status"] = status

    def list_outbox(self):
        return list(self.outbox)

    def add_compensation(self, appt_id: str):
        # Put a compensation event to cancel appointment
        self.outbox.append({
            "type": "cancel_appointment",
            "appointment_id": appt_id,
            "payload": {"id": appt_id},
            "attempts": 0,
        })

