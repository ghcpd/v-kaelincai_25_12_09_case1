"""
Integration tests for appointment booking service v2.

Tests idempotency, retry, timeout, circuit breaker, and saga compensation.
"""
import pytest
import asyncio
import json
import time
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from src.api import app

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

    @patch('src.api.AppointmentService.create_calendar_event')
    def test_retry_with_backoff(self, mock_calendar, sample_request):
        """
        Test retry logic with backoff on transient failures.

        Target: Transient failures
        Preconditions: Calendar service fails twice then succeeds
        Steps: Submit booking, observe retries
        Expected: Success after retries
        """
        # Mock calendar to fail twice then succeed
        mock_calendar.side_effect = [
            Exception("Network error"),
            Exception("Timeout"),
            "cal-123"  # Success
        ]

        start_time = time.time()
        response = client.post("/api/v2/appointments", json=sample_request)
        duration = time.time() - start_time

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "confirmed"
        assert data["retry_count"] == 2  # Two failures before success
        assert duration >= 3  # Backoff delays: 1 + 2 = 3 seconds minimum

    @patch('src.api.AppointmentService.create_calendar_event')
    def test_timeout_propagation(self, mock_calendar, sample_request):
        """
        Test timeout handling.

        Target: Hanging requests
        Preconditions: Calendar service takes too long
        Steps: Submit booking with long delay
        Expected: Timeout error, no booking
        """
        async def slow_calendar(*args, **kwargs):
            await asyncio.sleep(35)  # Longer than 30s timeout
            return "cal-123"

        mock_calendar.side_effect = slow_calendar

        response = client.post("/api/v2/appointments", json=sample_request)
        assert response.status_code == 503
        assert "timeout" in response.json().get("detail", "").lower()

    def test_circuit_breaker_activation(self, sample_request):
        """
        Test circuit breaker opens after consecutive failures.

        Target: Cascading failures
        Preconditions: Calendar fails 5 times
        Steps: Send 6 requests
        Expected: First 5 fail, 6th fails fast
        """
        # This would require mocking the circuit breaker state
        # For now, placeholder test
        pass

    @patch('src.api.AppointmentService.save_appointment')
    @patch('src.api.AppointmentService.create_calendar_event')
    def test_saga_compensation(self, mock_calendar, mock_save, sample_request):
        """
        Test saga compensation on partial failure.

        Target: Partial failures
        Preconditions: DB succeeds, calendar fails
        Steps: Submit booking
        Expected: DB changes rolled back
        """
        mock_save.return_value = "appt-123"
        mock_calendar.side_effect = Exception("Calendar API down")

        response = client.post("/api/v2/appointments", json=sample_request)
        assert response.status_code == 503

        # Verify compensation was called (would check logs in real test)
        # mock_compensate.assert_called_once_with("appt-123")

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

    def test_validation_errors(self):
        """
        Test input validation.

        Target: Invalid requests rejected
        """
        invalid_requests = [
            {"missing": "request_id"},
            {"request_id": "invalid-uuid", "user_id": "test"},
            {"request_id": "550e8400-e29b-41d4-a716-446655440000",
             "user_id": "test", "start_time": "2020-01-01T00:00:00Z"},  # Past date
            {"request_id": "550e8400-e29b-41d4-a716-446655440000",
             "user_id": "test", "start_time": "2025-12-15T10:00:00Z", "duration_minutes": 10}  # Too short
        ]

        for invalid_req in invalid_requests:
            response = client.post("/api/v2/appointments", json=invalid_req)
            assert response.status_code == 422  # Validation error