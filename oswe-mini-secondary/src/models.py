from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class AppointmentCreate(BaseModel):
    request_id: Optional[str] = Field(None, description="Client-provided idempotency / request id")
    user_id: str
    start_time: datetime
    end_time: datetime
    title: str = Field(..., max_length=200)
    notes: Optional[str] = Field(None, max_length=1000)
    attendees: List[str] = Field(default_factory=list)

class Appointment(BaseModel):
    id: str
    request_id: Optional[str]
    user_id: str
    start_time: datetime
    end_time: datetime
    title: str
    notes: Optional[str]
    attendees: List[str]
    status: str
    created_at: datetime

class AppointmentResponse(BaseModel):
    id: str
    status: str
    created_at: datetime

class CalendarEvent(BaseModel):
    appointment_id: str
    provider_event_id: str
    scheduled_at: datetime

