import uuid
from datetime import datetime
from typing import Dict, Optional
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type, RetryError

from .models import Appointment, AppointmentCreate
from .logging_config import get_logger
from mocks.calendar_mock import send_to_calendar

logger = get_logger()

# In-memory stores for demo purposes
APPOINTMENTS: Dict[str, Appointment] = {}
OUTBOX: Dict[str, dict] = {}
IDEMPOTENCY_STORE: Dict[str, dict] = {}
CIRCUIT_BREAKER = {'failures': 0, 'open_until': None}

# Circuit breaker config for demo
CB_MAX_FAILURES = 3
CB_COOLDOWN_SECONDS = 5


def now():
    return datetime.utcnow()


def create_appointment(data: AppointmentCreate, idempotency_key: Optional[str] = None) -> Appointment:
    # Idempotency handling
    if idempotency_key:
        if idempotency_key in IDEMPOTENCY_STORE:
            logger.info('idempotent_replay', idempotency_key=idempotency_key)
            return Appointment(**IDEMPOTENCY_STORE[idempotency_key])

    appointment_id = str(uuid.uuid4())
    ap = Appointment(
        appointment_id=appointment_id,
        customer_id=data.customer_id,
        start_time=data.start_time,
        end_time=data.end_time,
        status='pending',
        created_at=now(),
        updated_at=now(),
        metadata=data.metadata or {}
    )

    APPOINTMENTS[appointment_id] = ap

    # write outbox event
    OUTBOX[appointment_id] = {'appointment_id': appointment_id, 'attempts': 0, 'status': 'pending'}

    # save idempotent response
    if idempotency_key:
        IDEMPOTENCY_STORE[idempotency_key] = ap.dict()

    logger.info('appointment_created', appointment_id=appointment_id, status=ap.status)
    return ap


@retry(wait=wait_exponential(multiplier=0.1, min=0.1, max=2), stop=stop_after_attempt(5), retry=retry_if_exception_type((ConnectionError, TimeoutError)))
def deliver_outbox_item(appointment_id: str, timeout: float = 2.0):
    # Simple circuit breaker
    if CIRCUIT_BREAKER.get('open_until'):
        from datetime import datetime as dt
        if dt.utcnow() < CIRCUIT_BREAKER['open_until']:
            raise RuntimeError('circuit open')
        else:
            CIRCUIT_BREAKER['open_until'] = None
            CIRCUIT_BREAKER['failures'] = 0

    item = OUTBOX.get(appointment_id)
    if not item:
        raise KeyError('no outbox item')

    # attempt delivery
    try:
        item['attempts'] += 1
        logger.info('outbox_delivery_attempt', appointment_id=appointment_id, attempt=item['attempts'])
        response = send_to_calendar(appointment_id, payload={'appointment_id': appointment_id}, timeout=timeout)
        # mark success
        item['status'] = 'sent'
        APPOINTMENTS[appointment_id].status = 'confirmed'
        APPOINTMENTS[appointment_id].updated_at = now()
        logger.info('outbox_delivery_success', appointment_id=appointment_id, response=response)
        return response

    except ConnectionError as e:
        CIRCUIT_BREAKER['failures'] += 1
        if CIRCUIT_BREAKER['failures'] >= CB_MAX_FAILURES:
            from datetime import datetime as dt, timedelta
            CIRCUIT_BREAKER['open_until'] = dt.utcnow() + timedelta(seconds=CB_COOLDOWN_SECONDS)
            logger.warning('circuit_opened', appointment_id=appointment_id, failures=CIRCUIT_BREAKER['failures'])
        logger.warning('outbox_transient_failure', appointment_id=appointment_id, error=str(e))
        raise

    except Exception as e:
        # permanent failure -> compensation
        item['status'] = 'failed'
        APPOINTMENTS[appointment_id].status = 'failed'
        APPOINTMENTS[appointment_id].updated_at = now()
        logger.error('outbox_permanent_failure', appointment_id=appointment_id, error=str(e))
        # For demo, we perform a local compensation: mark failed and remove outbox
        raise


def process_outbox(max_items: int = 10, timeout: float = 2.0):
    processed = []
    for appointment_id, item in list(OUTBOX.items())[:max_items]:
        if item['status'] != 'pending':
            continue
        try:
            deliver_outbox_item(appointment_id, timeout=timeout)
            processed.append(appointment_id)
        except RetryError as re:
            logger.error('outbox_retry_exhausted', appointment_id=appointment_id, error=str(re))
        except Exception as e:
            logger.error('outbox_processing_error', appointment_id=appointment_id, error=str(e))
    return processed


def get_appointment(appointment_id: str) -> Optional[Appointment]:
    return APPOINTMENTS.get(appointment_id)


def reset_state():
    APPOINTMENTS.clear()
    OUTBOX.clear()
    IDEMPOTENCY_STORE.clear()
    CIRCUIT_BREAKER['failures'] = 0
    CIRCUIT_BREAKER['open_until'] = None
