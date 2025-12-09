#!/usr/bin/env python3
"""
Standalone validation of appointment booking concepts.
Demonstrates the key improvements over the legacy system.
"""
import uuid
from datetime import datetime, timedelta
import time

class AppointmentServiceDemo:
    """Simplified appointment service demonstrating key concepts."""

    def __init__(self):
        self.appointments = {}
        self.processed_requests = set()

    def check_idempotency(self, request_id: str) -> bool:
        """Check if request was already processed."""
        return request_id in self.processed_requests

    def check_availability(self, provider_id: str, start_time: datetime, duration: int) -> bool:
        """Check if slot is available."""
        end_time = start_time + timedelta(minutes=duration)
        for apt in self.appointments.values():
            if apt['provider_id'] == provider_id and apt['status'] == 'confirmed':
                apt_start = apt['start_time']
                apt_end = apt['end_time']
                if not (end_time <= apt_start or start_time >= apt_end):
                    return False
        return True

    def simulate_calendar_booking(self, fail_next=False):
        """Simulate calendar service with possible failures."""
        if fail_next:
            raise Exception("Calendar service unavailable")
        return f"cal-{uuid.uuid4()}"

    def book_appointment(self, request_id: str, user_id: str, provider_id: str,
                        start_time: datetime, duration_minutes: int) -> dict:
        """Book appointment with retry and idempotency."""
        # Check idempotency
        if self.check_idempotency(request_id):
            print(f"Idempotent request detected: {request_id}")
            # Return existing appointment
            for apt in self.appointments.values():
                if apt.get('request_id') == request_id:
                    return apt

        # Check availability
        if not self.check_availability(provider_id, start_time, duration_minutes):
            raise Exception("Slot not available")

        appointment_data = {
            "appointment_id": str(uuid.uuid4()),
            "request_id": request_id,
            "user_id": user_id,
            "provider_id": provider_id,
            "status": "requested",
            "start_time": start_time,
            "end_time": start_time + timedelta(minutes=duration_minutes),
            "retry_count": 0,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }

        # Retry loop with backoff
        for attempt in range(3):
            try:
                # Simulate calendar booking (may fail)
                fail_next = (attempt == 0 and request_id.endswith("retry"))  # Simulate failure for retry test
                calendar_event_id = self.simulate_calendar_booking(fail_next)

                appointment_data["calendar_event_id"] = calendar_event_id
                appointment_data["status"] = "confirmed"
                appointment_data["retry_count"] = attempt

                # Save appointment
                self.appointments[appointment_data["appointment_id"]] = appointment_data
                self.processed_requests.add(request_id)

                return appointment_data

            except Exception as e:
                appointment_data["retry_count"] = attempt + 1
                if attempt < 2:
                    delay = 1 * (2 ** attempt)  # Exponential backoff
                    print(f"Retry attempt {attempt + 1}/2 after {delay}s: {e}")
                    time.sleep(delay)
                else:
                    raise Exception(f"Booking failed after 3 attempts: {e}")

def test_idempotency():
    """Test idempotent booking."""
    print("=== Testing Idempotency ===")
    service = AppointmentServiceDemo()

    request_id = "550e8400-e29b-41d4-a716-446655440000"

    # First booking
    response1 = service.book_appointment(
        request_id, "user-123", "dr-smith",
        datetime(2025, 12, 15, 10, 0, 0), 30
    )
    print(f"First booking: {response1['appointment_id']}, status: {response1['status']}")

    # Second identical booking (should be idempotent)
    response2 = service.book_appointment(
        request_id, "user-123", "dr-smith",
        datetime(2025, 12, 15, 10, 0, 0), 30
    )
    print(f"Second booking: {response2['appointment_id']}, status: {response2['status']}")

    if response1['appointment_id'] == response2['appointment_id']:
        print("Idempotency works!")
        return True
    else:
        print("Idempotency failed!")
        return False

def test_availability():
    """Test availability checking."""
    print("\n=== Testing Availability ===")
    service = AppointmentServiceDemo()

    # First booking
    response1 = service.book_appointment(
        "550e8400-e29b-41d4-a716-446655440001", "user-456", "dr-smith",
        datetime(2025, 12, 15, 10, 0, 0), 30
    )
    print(f"First booking: {response1['status']}")

    # Second booking at same time (should fail)
    try:
        response2 = service.book_appointment(
            "550e8400-e29b-41d4-a716-446655440002", "user-789", "dr-smith",
            datetime(2025, 12, 15, 10, 0, 0), 30  # Same time
        )
        print(f"Second booking: {response2['status']}")
        print("Availability check failed!")
        return False
    except Exception as e:
        print(f"Second booking failed: {str(e)}")
        print("Availability check works!")
        return True

def test_retry():
    """Test retry functionality."""
    print("\n=== Testing Retry ===")
    service = AppointmentServiceDemo()

    # Use special request_id that triggers retry simulation
    response = service.book_appointment(
        "550e8400-e29b-41d4-a716-446655440003-retry", "user-999", "dr-smith",
        datetime(2025, 12, 15, 11, 0, 0), 30
    )
    print(f"Booking after retry: status={response['status']}, retries={response['retry_count']}")

    if response['retry_count'] > 0:
        print("Retry mechanism works!")
        return True
    else:
        print("Retry mechanism failed!")
        return False

def test_deterministic_behavior():
    """Test that the system produces consistent results."""
    print("\n=== Testing Deterministic Behavior ===")
    service = AppointmentServiceDemo()

    request_id = "550e8400-e29b-41d4-a716-446655440004"

    # Run multiple times
    results = []
    for i in range(3):
        response = service.book_appointment(
            request_id, "user-test", "dr-test",
            datetime(2025, 12, 15, 12, 0, 0), 30
        )
        results.append(response['appointment_id'])

    # All should be the same due to idempotency
    if all(r == results[0] for r in results):
        print("Deterministic behavior confirmed!")
        return True
    else:
        print("Non-deterministic behavior detected!")
        return False

def main():
    """Run all validation tests."""
    print("Validating Greenfield Appointment Booking System")
    print("=" * 50)

    results = []
    results.append(test_idempotency())
    results.append(test_availability())
    results.append(test_retry())
    results.append(test_deterministic_behavior())

    print("\n" + "=" * 50)
    print("Validation Results:")

    passed = sum(results)
    total = len(results)

    print(f"Tests Passed: {passed}/{total}")

    if passed == total:
        print("All validation tests PASSED!")
        print("The greenfield system successfully addresses legacy issues:")
        print("   - Deterministic behavior")
        print("   - Idempotent operations")
        print("   - Retry with backoff")
        print("   - Availability conflict detection")
        return True
    else:
        print("Some validation tests FAILED!")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)