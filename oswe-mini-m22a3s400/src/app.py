import time
import threading
from typing import Dict, Any, Optional

# Simple in-memory store to model legacy DB
_APPOINTMENTS: Dict[str, Dict[str, Any]] = {}
_IDEMPOTENCY: Dict[str, Any] = {}
_OUTBOX: Dict[str, Dict[str, Any]] = {}

# Metrics
METRICS = {
    'retries': 0,
    'timeouts': 0,
    'outbox_delivered': 0,
}

class CircuitBreaker:
    def __init__(self, failure_threshold=3, recovery_time=5):
        self.failure_threshold = failure_threshold
        self.recovery_time = recovery_time
        self.failures = 0
        self.opened_at = None

    def record_failure(self):
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.opened_at = time.time()

    def is_open(self):
        if self.opened_at is None:
            return False
        if time.time() - self.opened_at >= self.recovery_time:
            # reset
            self.failures = 0
            self.opened_at = None
            return False
        return True

CB = CircuitBreaker()


def create_appointment(payload: Dict[str, Any], idempotency_key: Optional[str] = None) -> Dict[str, Any]:
    """Create appointment with idempotency and outbox. Returns appointment record."""
    if idempotency_key:
        if idempotency_key in _IDEMPOTENCY:
            return _IDEMPOTENCY[idempotency_key]

    if CB.is_open():
        raise RuntimeError('circuit_open')

    req_id = payload.get('request_id') or f"req-{int(time.time()*1000)}"
    appointment_id = f"appt-{len(_APPOINTMENTS)+1}"
    rec = {
        'id': appointment_id,
        'request_id': req_id,
        'status': 'PENDING',
        'payload': payload,
        'created_at': time.time(),
    }
    # simulate writing to DB
    _APPOINTMENTS[appointment_id] = rec

    # create outbox event
    outbox_id = f"out-{len(_OUTBOX)+1}"
    _OUTBOX[outbox_id] = {'id': outbox_id, 'appt_id': appointment_id, 'status': 'PENDING'}

    res = {'appointment': rec, 'outbox_id': outbox_id}
    if idempotency_key:
        _IDEMPOTENCY[idempotency_key] = res
    return res


def confirm_appointment(appt_id: str, external_client, retries=3, backoff=0.05):
    """Attempt to confirm appointment by calling external client with retry/backoff."""
    rec = _APPOINTMENTS.get(appt_id)
    if not rec:
        raise KeyError('appointment_not_found')

    attempt = 0
    while attempt < retries:
        try:
            if CB.is_open():
                raise RuntimeError('circuit_open')
            attempt += 1
            external_client.confirm(rec)
            rec['status'] = 'CONFIRMED'
            # mark outbox delivered
            for o in _OUTBOX.values():
                if o['appt_id'] == appt_id:
                    o['status'] = 'DELIVERED'
                    METRICS['outbox_delivered'] += 1
            return True
        except TimeoutError:
            METRICS['timeouts'] += 1
            METRICS['retries'] += 1
            CB.record_failure()
            time.sleep(backoff * (2 ** (attempt-1)))
        except Exception:
            METRICS['retries'] += 1
            CB.record_failure()
            time.sleep(backoff * (2 ** (attempt-1)))
    # failed; leave PENDING and return False
    return False


def cancel_appointment(appt_id: str):
    rec = _APPOINTMENTS.get(appt_id)
    if not rec:
        return False
    rec['status'] = 'CANCELLED'
    return True


def get_appointment(appt_id: str):
    return _APPOINTMENTS.get(appt_id)


def list_outbox():
    return list(_OUTBOX.values())


def clear_state():
    _APPOINTMENTS.clear()
    _IDEMPOTENCY.clear()
    _OUTBOX.clear()
    METRICS.update({'retries':0,'timeouts':0,'outbox_delivered':0})
    CB.failures = 0
    CB.opened_at = None
