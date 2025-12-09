"""
Calendar client that simulates remote calendar provider calls.
Exposes an interface that can be swapped for mocks in tests.
"""
from typing import Dict, Any
from datetime import datetime
import time

class CalendarClient:
    def __init__(self, behavior: str = "normal", delay_seconds: float = 0.0):
        # behavior: normal -> succeed; fail -> always fails; flaky -> succeed after attempts
        self.behavior = behavior
        self.delay = delay_seconds
        self.attempts = 0

    def create_event(self, appt: Dict[str, Any]) -> Dict[str, Any]:
        """Simulate remote calendar provider event creation."""
        self.attempts += 1
        if self.delay > 0:
            time.sleep(self.delay)

        if self.behavior == "normal":
            return {"provider_event_id": f"evt_{appt['id']}", "scheduled_at": datetime.utcnow().isoformat()}
        elif self.behavior == "fail":
            raise Exception("Calendar provider unreachable")
        elif self.behavior == "flaky":
            # Succeed only on the 2nd attempt
            if self.attempts >= 2:
                return {"provider_event_id": f"evt_{appt['id']}", "scheduled_at": datetime.utcnow().isoformat()}
            raise Exception("Transient error")
        elif self.behavior == "slow":
            # simulate a slow provider but succeed
            time.sleep(0.5)
            return {"provider_event_id": f"evt_{appt['id']}", "scheduled_at": datetime.utcnow().isoformat()}
        else:
            raise Exception("Unknown behavior")

