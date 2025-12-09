"""
Integration tests for appointment booking service v2.

Tests idempotency, retry, and availability checking.
"""
import pytest
import time
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from src.api_simple import app

client = TestClient(app)


class TestAppointmentBookingV2:
    """Integration tests for the new appointment booking system."""

    @pytest.fixture
    def sample_request(self):
        """Sample booking request."""
        return {
            "request_id": "550e8400-e29b-41d4-a716-446655440000",
            "user_id": "user-123",
            "provider_id": "dr-smith",
            "service_type": "consultation",
            "start_time": "2025-12-15T10:00:00Z",
            "duration_minutes": 30,
            "notes": "Test appointment"
        }

    def test_idempotent_booking(self, sample_request):
        """
        Test that identical requests produce identical results.

        Target: Double booking prevention
        Preconditions: Slot available
        Steps: Send same request twice
        Expected: Same appointment_id returned
        """
        # First request
        response1 = client.post("/api/v2/appointments", json=sample_request)
        assert response1.status_code == 200
        data1 = response1.json()

        # Second identical request
        response2 = client.post("/api/v2/appointments", json=sample_request)
        assert response2.status_code == 200
        data2 = response2.json()

        # Should return same appointment
        assert data1["appointment_id"] == data2["appointment_id"]
        assert data1["status"] == "confirmed"
        assert data2["status"] == "confirmed"

    def test_retry_with_backoff(self, sample_request):
        """
        Test retry logic with backoff on transient failures.

        Target: Transient failures
        Preconditions: Calendar service fails then succeeds
        Steps: Submit booking, observe retry
        Expected: Success after retry
        """
        # Set service to fail next call
        from src.api_simple import service
        service._fail_next = True

        start_time = time.time()
        response = client.post("/api/v2/appointments", json=sample_request)
        duration = time.time() - start_time

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "confirmed"
        assert data["retry_count"] == 1  # One retry after initial failure
        assert duration >= 1  # At least 1 second delay

    def test_availability_conflict(self, sample_request):
        """
        Test booking conflict detection.

        Target: Double booking prevention
        Preconditions: Slot already booked
        Steps: Book slot, then try to book overlapping slot
        Expected: Second booking fails
        """
        # First booking
        response1 = client.post("/api/v2/appointments", json=sample_request)
        assert response1.status_code == 200

        # Second booking at same time
        response2 = client.post("/api/v2/appointments", json=sample_request)
        assert response2.status_code == 409  # Conflict

    def test_validation_errors(self):
        """
        Test input validation.

        Target: Invalid requests rejected
        """
        invalid_requests = [
            {"request_id": "invalid-uuid", "user_id": "test", "provider_id": "dr-test",
             "service_type": "test", "start_time": "2025-12-15T10:00:00Z", "duration_minutes": 30},
            {"request_id": "550e8400-e29b-41d4-a716-446655440000",
             "user_id": "test", "provider_id": "dr-test", "service_type": "test",
             "start_time": "2020-01-01T00:00:00Z", "duration_minutes": 30},  # Past date
            {"request_id": "550e8400-e29b-41d4-a716-446655440000",
             "user_id": "test", "provider_id": "dr-test", "service_type": "test",
             "start_time": "2025-12-15T10:00:00Z", "duration_minutes": 10}  # Too short
        ]

        for invalid_req in invalid_requests:
            response = client.post("/api/v2/appointments", json=invalid_req)
            assert response.status_code == 422  # Validation error

    def test_healthy_path(self, sample_request):
        """
        Test normal successful booking.

        Target: Normal operation
        Preconditions: All services healthy
        Steps: Submit valid request
        Expected: Appointment confirmed
        """
        response = client.post("/api/v2/appointments", json=sample_request)
        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "confirmed"
        assert "appointment_id" in data
        assert "calendar_event_id" in data
        assert data["retry_count"] == 0

        # Validate time calculations
        start = datetime.fromisoformat(data["start_time"].replace('Z', '+00:00'))
        end = datetime.fromisoformat(data["end_time"].replace('Z', '+00:00'))
        assert (end - start).total_seconds() == 30 * 60  # 30 minutes

    def test_health_check(self):
        """
        Test health check endpoint.

        Target: Service availability
        """
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy", "service": "appointment-v2"}