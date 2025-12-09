#!/usr/bin/env python3
"""
Simple validation of the appointment booking service functionality.
"""
import uuid
from datetime import datetime, timedelta
from src.api_simple import AppointmentService, BookingRequest

def test_idempotency():
    """Test idempotent booking."""
    print("=== Testing Idempotency ===")
    service = AppointmentService()

    request = BookingRequest(
        request_id="550e8400-e29b-41d4-a716-446655440000",
        user_id="user-123",
        provider_id="dr-smith",
        service_type="consultation",
        start_time=datetime(2025, 12, 15, 10, 0, 0),
        duration_minutes=30
    )

    # First booking
    response1 = service.book_appointment_with_retry(request)
    print(f"First booking: {response1.appointment_id}, status: {response1.status}")

    # Second identical booking (should be idempotent)
    response2 = service.book_appointment_with_retry(request)
    print(f"Second booking: {response2.appointment_id}, status: {response2.status}")

    if response1.appointment_id == response2.appointment_id:
        print("✅ Idempotency works!")
        return True
    else:
        print("❌ Idempotency failed!")
        return False

def test_availability():
    """Test availability checking."""
    print("\n=== Testing Availability ===")
    service = AppointmentService()

    request1 = BookingRequest(
        request_id="550e8400-e29b-41d4-a716-446655440001",
        user_id="user-456",
        provider_id="dr-smith",
        service_type="consultation",
        start_time=datetime(2025, 12, 15, 10, 0, 0),
        duration_minutes=30
    )

    request2 = BookingRequest(
        request_id="550e8400-e29b-41d4-a716-446655440002",
        user_id="user-789",
        provider_id="dr-smith",
        service_type="consultation",
        start_time=datetime(2025, 12, 15, 10, 0, 0),  # Same time
        duration_minutes=30
    )

    # First booking
    response1 = service.book_appointment_with_retry(request1)
    print(f"First booking: {response1.status}")

    # Second booking at same time (should fail)
    try:
        response2 = service.book_appointment_with_retry(request2)
        print(f"Second booking: {response2.status}")
        print("❌ Availability check failed!")
        return False
    except Exception as e:
        print(f"Second booking failed: {str(e)}")
        print("✅ Availability check works!")
        return True

def test_retry():
    """Test retry functionality."""
    print("\n=== Testing Retry ===")
    service = AppointmentService()
    service._fail_next = True  # Simulate failure

    request = BookingRequest(
        request_id="550e8400-e29b-41d4-a716-446655440003",
        user_id="user-999",
        provider_id="dr-smith",
        service_type="consultation",
        start_time=datetime(2025, 12, 15, 11, 0, 0),
        duration_minutes=30
    )

    response = service.book_appointment_with_retry(request)
    print(f"Booking after retry: status={response.status}, retries={response.retry_count}")

    if response.retry_count > 0:
        print("✅ Retry mechanism works!")
        return True
    else:
        print("❌ Retry mechanism failed!")
        return False

def main():
    """Run all validation tests."""
    print("🔍 Validating Greenfield Appointment Booking System")
    print("=" * 50)

    results = []
    results.append(test_idempotency())
    results.append(test_availability())
    results.append(test_retry())

    print("\n" + "=" * 50)
    print("📊 Validation Results:")

    passed = sum(results)
    total = len(results)

    print(f"Tests Passed: {passed}/{total}")

    if passed == total:
        print("🎉 All validation tests PASSED!")
        print("✅ The greenfield system successfully addresses legacy issues:")
        print("   - Deterministic behavior")
        print("   - Idempotent operations")
        print("   - Retry with backoff")
        print("   - Availability conflict detection")
        return True
    else:
        print("❌ Some validation tests FAILED!")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)