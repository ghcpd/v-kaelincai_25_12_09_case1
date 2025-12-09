from pydantic import BaseModel, Field
from typing import Optional, Literal, Dict, Any
from datetime import datetime

class AppointmentCreate(BaseModel):
    # request_id removed to avoid pydantic optional-type inference issues in some environments
    # avoid Field constraints that may not be enforced across pydantic versions
    customer_id: str
    start_time: datetime
    end_time: datetime
    metadata: Dict[str, Any] = {}

class Appointment(BaseModel):
    appointment_id: str
    customer_id: str
    start_time: datetime
    end_time: datetime
    status: Literal['pending','confirmed','cancelled','failed']
    created_at: datetime
    updated_at: datetime
    metadata: Dict[str, Any] = {}

class ErrorResponse(BaseModel):
    error: str
    code: str | None = None
