"""
Greenfield Appointment Booking Service v2.

Simplified version demonstrating deterministic, idempotent appointment booking.
"""
import uuid
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional, Dict, Any
import logging
import time

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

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


class BookingRequest(BaseModel):
    request_id: str
    user_id: str
    provider_id: str
    service_type: str
    start_time: datetime
    duration_minutes: int
    notes: Optional[str] = None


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
        self.appointments = {}  # In-memory storage for demo
        self.processed_requests = set()  # For idempotency

    def check_idempotency(self, request_id: str) -> Optional[Dict[str, Any]]:
        """Check if request was already processed."""
        if request_id in self.processed_requests:
            # Return existing appointment (simplified)
            for apt in self.appointments.values():
                if apt.get('request_id') == request_id:
                    return apt
        return None

    def check_availability(self, provider_id: str, start_time: datetime, duration: int) -> bool:
        """Check if slot is available."""
        # Simplified: check no overlapping appointments
        end_time = start_time + timedelta(minutes=duration)
        for apt in self.appointments.values():
            if apt['provider_id'] == provider_id and apt['status'] == 'confirmed':
                apt_start = apt['start_time']
                apt_end = apt['end_time']
                if not (end_time <= apt_start or start_time >= apt_end):
                    return False
        return True

    def create_calendar_event(self, appointment_data: Dict[str, Any]) -> str:
        """Simulate calendar event creation."""
        # Simulate occasional failures for testing
        if hasattr(self, '_fail_next') and self._fail_next:
            self._fail_next = False
            raise HTTPException(status_code=503, detail="Calendar service unavailable")

        return f"cal-{uuid.uuid4()}"

    def save_appointment(self, appointment: Dict[str, Any]) -> str:
        """Save appointment."""
        appointment_id = str(uuid.uuid4())
        self.appointments[appointment_id] = appointment
        self.processed_requests.add(appointment['request_id'])
        return appointment_id

    def compensate_booking(self, appointment_id: str):
        """Saga compensation: undo booking steps."""
        logger.info(f"Compensation: Deleting appointment {appointment_id}")
        if appointment_id in self.appointments:
            del self.appointments[appointment_id]

    def book_appointment_with_retry(self, request: BookingRequest) -> BookingResponse:
        """Main booking logic with retry and compensation."""
        start_time = time.time()

        # Manual validation since @validator doesn't work with pydantic 1.10.9
        try:
            uuid.UUID(request.request_id)
        except ValueError:
            raise HTTPException(status_code=422, detail="request_id must be a valid UUID")

        if request.start_time <= datetime.now():
            raise HTTPException(status_code=422, detail="start_time must be in the future")

        if not (15 <= request.duration_minutes <= 480):
            raise HTTPException(status_code=422, detail="duration_minutes must be between 15 and 480")

        # Check idempotency
        existing = self.check_idempotency(request.request_id)
        if existing:
            logger.info(f"Idempotent request detected: {request.request_id}")
            return BookingResponse(**existing)

        # Validate availability
        if not self.check_availability(
            request.provider_id, request.start_time, request.duration_minutes
        ):
            raise HTTPException(status_code=409, detail="Slot not available")

        appointment_data = {
            "request_id": request.request_id,
            "status": AppointmentStatus.REQUESTED,
            "start_time": request.start_time,
            "end_time": request.start_time + timedelta(minutes=request.duration_minutes),
            "provider_id": request.provider_id,
            "user_id": request.user_id,
            "service_type": request.service_type,
            "retry_count": 0,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }

        # Retry loop with backoff (simplified)
        for attempt in range(3):  # 3 attempts total
            try:
                # Create calendar event
                calendar_event_id = self.create_calendar_event(appointment_data)

                appointment_data["calendar_event_id"] = calendar_event_id
                appointment_data["status"] = AppointmentStatus.CONFIRMED
                appointment_data["retry_count"] = attempt

                # Save to storage
                appointment_id = self.save_appointment(appointment_data)

                logger.info(f"Appointment booked successfully: {appointment_id}", extra={
                    "request_id": request.request_id,
                    "user_id": request.user_id,
                    "operation": "book_appointment",
                    "status": "success",
                    "duration_ms": int((time.time() - start_time) * 1000),
                    "retry_count": attempt
                })

                return BookingResponse(appointment_id=appointment_id, **appointment_data)

            except Exception as e:
                appointment_data["retry_count"] = attempt + 1
                if attempt < 2:  # 2 retries
                    delay = 1 * (2 ** attempt)  # Exponential backoff
                    logger.warning(f"Retry attempt {attempt + 1}/2 after {delay}s", extra={
                        "request_id": request.request_id,
                        "error": str(e)
                    })
                    time.sleep(delay)
                else:
                    # Compensation
                    self.compensate_booking(appointment_data.get("appointment_id", ""))
                    logger.error(f"Booking failed after 3 attempts", extra={
                        "request_id": request.request_id,
                        "status": "failure",
                        "error_code": "MAX_RETRIES_EXCEEDED"
                    })
                    raise HTTPException(status_code=503, detail="Booking failed after retries")


service = AppointmentService()


@app.post("/api/v2/appointments", response_model=BookingResponse)
def book_appointment(request: BookingRequest) -> BookingResponse:
    """
    Book an appointment with idempotency, retry, and compensation.

    Lifecycle: init → requested → confirmed/failed
    Crash points: Calendar timeout, storage deadlock
    """
    return service.book_appointment_with_retry(request)


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "appointment-v2"}