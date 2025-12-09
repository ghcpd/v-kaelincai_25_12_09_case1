"""
Greenfield Appointment Booking Service v2.

This service provides deterministic, idempotent appointment booking with
resilience patterns (retry, timeout, circuit breaker, saga compensation).
"""
import asyncio
import uuid
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional, Dict, Any
import logging
import time

from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, validator
import aiohttp
from circuitbreaker import circuit
import asyncpg  # Assuming PostgreSQL

# Configure structured logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Appointment Booking Service v2")


class AppointmentStatus(str, Enum):
    INIT = "init"
    REQUESTED = "requested"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"
    TIMEOUT = "timeout"


class BookingRequest(BaseModel):
    request_id: str
    user_id: str
    provider_id: str
    service_type: str
    start_time: datetime
    duration_minutes: int
    notes: Optional[str] = None

    @validator('request_id')
    def request_id_must_be_uuid(cls, v):
        try:
            uuid.UUID(v)
            return v
        except ValueError:
            raise ValueError('request_id must be a valid UUID')

    @validator('start_time')
    def start_time_must_be_future(cls, v):
        if v <= datetime.now():
            raise ValueError('start_time must be in the future')
        return v

    @validator('duration_minutes')
    def duration_valid(cls, v):
        if not (15 <= v <= 480):
            raise ValueError('duration_minutes must be between 15 and 480')
        return v


class BookingResponse(BaseModel):
    appointment_id: str
    status: AppointmentStatus
    start_time: datetime
    end_time: datetime
    calendar_event_id: Optional[str]
    retry_count: int
    created_at: datetime
    updated_at: datetime


class AppointmentService:
    def __init__(self):
        self.db_pool = None  # Initialize with actual DB connection
        self.calendar_base_url = "http://calendar-service:8000"
        self.timeout = aiohttp.ClientTimeout(total=30)
        self.retry_attempts = 3
        self.backoff_base = 2

    async def check_idempotency(self, request_id: str) -> Optional[Dict[str, Any]]:
        """Check if request was already processed."""
        # DB query would go here
        return None  # Placeholder

    async def check_availability(self, provider_id: str, start_time: datetime, duration: int) -> bool:
        """Check if slot is available."""
        # DB query + calendar check
        return True  # Placeholder

    @circuit(failure_threshold=5, recovery_timeout=60)
    async def create_calendar_event(self, appointment_data: Dict[str, Any]) -> str:
        """Create calendar event with circuit breaker."""
        async with aiohttp.ClientSession(timeout=self.timeout) as session:
            async with session.post(
                f"{self.calendar_base_url}/events",
                json=appointment_data
            ) as response:
                if response.status != 201:
                    raise HTTPException(status_code=response.status, detail="Calendar creation failed")
                data = await response.json()
                return data["event_id"]

    async def save_appointment(self, appointment: Dict[str, Any]) -> str:
        """Save appointment to database."""
        # DB insert with transaction
        return str(uuid.uuid4())  # Placeholder

    async def compensate_booking(self, appointment_id: str):
        """Saga compensation: undo booking steps."""
        logger.info(f"Compensation: Deleting appointment {appointment_id}")
        # Delete from DB, cancel calendar event
        pass

    async def book_appointment_with_retry(self, request: BookingRequest) -> BookingResponse:
        """Main booking logic with retry and compensation."""
        start_time = time.time()

        # Check idempotency
        existing = await self.check_idempotency(request.request_id)
        if existing:
            logger.info(f"Idempotent request detected: {request.request_id}")
            return BookingResponse(**existing)

        # Validate availability
        if not await self.check_availability(
            request.provider_id, request.start_time, request.duration_minutes
        ):
            raise HTTPException(status_code=409, detail="Slot not available")

        appointment_data = {
            "appointment_id": str(uuid.uuid4()),
            "status": AppointmentStatus.REQUESTED,
            "start_time": request.start_time,
            "end_time": request.start_time + timedelta(minutes=request.duration_minutes),
            "retry_count": 0,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }

        # Retry loop with backoff
        for attempt in range(self.retry_attempts + 1):
            try:
                # Create calendar event (circuit breaker protected)
                calendar_event_id = await self.create_calendar_event({
                    "title": f"Appointment - {request.service_type}",
                    "start": request.start_time.isoformat(),
                    "end": appointment_data["end_time"].isoformat(),
                    "provider_id": request.provider_id
                })

                appointment_data["calendar_event_id"] = calendar_event_id
                appointment_data["status"] = AppointmentStatus.CONFIRMED

                # Save to database
                appointment_id = await self.save_appointment(appointment_data)

                logger.info(f"Appointment booked successfully: {appointment_id}", extra={
                    "request_id": request.request_id,
                    "user_id": request.user_id,  # Would be masked in real logging
                    "operation": "book_appointment",
                    "status": "success",
                    "duration_ms": int((time.time() - start_time) * 1000),
                    "retry_count": attempt
                })

                return BookingResponse(appointment_id=appointment_id, **appointment_data)

            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                appointment_data["retry_count"] = attempt + 1
                if attempt < self.retry_attempts:
                    delay = self.backoff_base ** attempt
                    logger.warning(f"Retry attempt {attempt + 1}/{self.retry_attempts} after {delay}s", extra={
                        "request_id": request.request_id,
                        "error": str(e)
                    })
                    await asyncio.sleep(delay)
                else:
                    # Compensation
                    await self.compensate_booking(appointment_data.get("appointment_id"))
                    logger.error(f"Booking failed after {self.retry_attempts} retries", extra={
                        "request_id": request.request_id,
                        "status": "failure",
                        "error_code": "MAX_RETRIES_EXCEEDED"
                    })
                    raise HTTPException(status_code=503, detail="Booking failed after retries")

            except Exception as e:
                await self.compensate_booking(appointment_data.get("appointment_id"))
                logger.error(f"Unexpected error during booking", extra={
                    "request_id": request.request_id,
                    "status": "failure",
                    "error_code": "INTERNAL_ERROR"
                })
                raise


service = AppointmentService()


@app.post("/api/v2/appointments", response_model=BookingResponse)
async def book_appointment(request: BookingRequest) -> BookingResponse:
    """
    Book an appointment with idempotency, retry, and compensation.

    Lifecycle: init → requested → confirmed/failed
    Crash points: Calendar timeout, DB deadlock, network failures
    """
    return await service.book_appointment_with_retry(request)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "appointment-v2"}