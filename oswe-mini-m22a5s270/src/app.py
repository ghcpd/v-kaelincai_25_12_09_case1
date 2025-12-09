from fastapi import FastAPI, Header, HTTPException
from .models import AppointmentCreate, Appointment, ErrorResponse
from .service import create_appointment, get_appointment, process_outbox, reset_state
from .logging_config import get_logger

app = FastAPI(title='Appointment Service v2')
logger = get_logger()


@app.post('/appointments', response_model=Appointment, responses={400: {'model': ErrorResponse}})
def create_appointment_endpoint(payload: AppointmentCreate, idempotency_key: str = Header(None)):
    if payload.start_time >= payload.end_time:
        raise HTTPException(status_code=400, detail='start_time must be before end_time')
    ap = create_appointment(payload, idempotency_key=idempotency_key)
    return ap


@app.get('/appointments/{appointment_id}', response_model=Appointment)
def get_appointment_endpoint(appointment_id: str):
    ap = get_appointment(appointment_id)
    if not ap:
        raise HTTPException(status_code=404, detail='not found')
    return ap


@app.post('/_admin/process-outbox')
def admin_process_outbox(max_items: int = 10):
    processed = process_outbox(max_items=max_items)
    return {'processed': processed}


@app.post('/_admin/reset')
def admin_reset():
    reset_state()
    return {'status': 'reset'}
