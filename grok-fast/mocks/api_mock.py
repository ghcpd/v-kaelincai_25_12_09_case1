"""
Mock service for /api/v2 appointment booking API.

Simulates different response behaviors: immediate success, pending, delayed.
"""
import asyncio
import uuid
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import random

app = FastAPI(title="Appointment Booking Mock API")


class BookingRequest(BaseModel):
    request_id: str
    user_id: str
    provider_id: str
    service_type: str
    start_time: datetime
    duration_minutes: int
    notes: str = None


class BookingResponse(BaseModel):
    appointment_id: str
    status: str
    start_time: datetime
    end_time: datetime
    calendar_event_id: str = None
    retry_count: int
    created_at: datetime
    updated_at: datetime


@app.post("/api/v2/appointments", response_model=BookingResponse)
async def mock_book_appointment(request: BookingRequest) -> BookingResponse:
    """
    Mock booking endpoint with configurable behaviors.

    Query params:
    - mode: immediate|pending|delayed|failure
    - delay: seconds to delay response
    - fail_rate: probability of failure (0.0-1.0)
    """
    from fastapi import Query
    mode = Query("immediate")
    delay = Query(0, ge=0)
    fail_rate = Query(0.0, ge=0.0, le=1.0)

    # Simulate failure
    if random.random() < fail_rate:
        raise HTTPException(status_code=503, detail="Simulated service failure")

    # Simulate delay
    if delay > 0:
        await asyncio.sleep(delay)

    # Generate response based on mode
    appointment_id = str(uuid.uuid4())
    now = datetime.now()

    if mode == "immediate":
        status = "confirmed"
        calendar_event_id = f"cal-{uuid.uuid4()}"
        retry_count = 0
    elif mode == "pending":
        status = "requested"
        calendar_event_id = None
        retry_count = 1
    elif mode == "delayed":
        status = "confirmed"
        calendar_event_id = f"cal-{uuid.uuid4()}"
        retry_count = 2
    else:
        raise HTTPException(status_code=400, detail="Invalid mode")

    return BookingResponse(
        appointment_id=appointment_id,
        status=status,
        start_time=request.start_time,
        end_time=request.start_time + timedelta(minutes=request.duration_minutes),
        calendar_event_id=calendar_event_id,
        retry_count=retry_count,
        created_at=now,
        updated_at=now
    )


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "mock-appointment-v2"}