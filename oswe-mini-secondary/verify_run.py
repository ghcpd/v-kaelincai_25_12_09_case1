"""Lightweight verification harness for oswe-mini-secondary core components (no FastAPI required).
This script exercises the InMemoryStore, CalendarClient and outbox processing logic.
Run with: python verify_run.py
"""
from src.store import InMemoryStore
from src.calendar_client import CalendarClient
from datetime import datetime

print('\n=== Verification run: InMemoryStore & CalendarClient ===')
store = InMemoryStore()

# Test 1: Idempotency
print('\n-- Test 1: Idempotency')
payload = {
    'user_id': 'user_3',
    'start_time': datetime.utcnow(),
    'end_time': datetime.utcnow(),
    'title': 'Idempotency test',
    'attendees': []
}
req_id = 'idem-key-1'
first = store.create_appointment(payload, request_id=req_id)
second = store.create_appointment(payload, request_id=req_id)
assert first['id'] == second['id'], 'Idempotency failed - IDs differ'
print('PASS: same id returned for repeated request id')

# Test 2: Outbox added
print('\n-- Test 2: Outbox created')
outbox = store.list_outbox()
assert len(outbox) >= 1 and outbox[0]['type']=='create_appointment', 'Outbox create event missing'
print('PASS: outbox contains create event')

# Test 3: Flaky provider -> process-outbox retries -> success
print('\n-- Test 3: Flaky provider retry path')
store2 = InMemoryStore()
calendar = CalendarClient(behavior='flaky')
payload2 = {
    'user_id': 'user_flaky',
    'start_time': datetime.utcnow(),
    'end_time': datetime.utcnow(),
    'title': 'Flaky test',
}
appt = store2.create_appointment(payload2, request_id='flaky-1')
print('created appointment id', appt['id'])
# simulate processing attempts
for attempt in range(3):
    try:
        ev = store2.list_outbox()[0]
        store2.mark_event_attempt(0)
        result = calendar.create_event(ev['payload'])
        store2.update_status(ev['appointment_id'], 'confirmed')
        store2.remove_outbox(0)
        print('Attempt', attempt+1, '-> success')
        break
    except Exception as e:
        print('Attempt', attempt+1, '-> failed (simulated):', str(e))
else:
    raise AssertionError('Flaky provider did not succeed within attempts')
assert store2.get_appointment(appt['id'])['status']=='confirmed'
print('PASS: flaky provider eventually succeeded after retry')

# Test 4: Always-fail provider -> compensation added on exhausting attempts
print('\n-- Test 4: Provider always failing leads to compensation')
store3 = InMemoryStore()
calendar_fail = CalendarClient(behavior='fail')
payload3 = {
    'user_id': 'user_fail',
    'start_time': datetime.utcnow(),
    'end_time': datetime.utcnow(),
    'title': 'Fail test'
}
appt3 = store3.create_appointment(payload3, request_id='fail-1')
# process outbox more times than MAX_ATTEMPTS used in app (defaults don't apply here, so we simulate 5 attempts)
max_attempts = 5
for i in range(max_attempts):
    try:
        ev = store3.list_outbox()[0]
        store3.mark_event_attempt(0)
        calendar_fail.create_event(ev['payload'])
        store3.update_status(ev['appointment_id'], 'confirmed')
        store3.remove_outbox(0)
        break
    except Exception as e:
        print('Attempt', i+1, 'failed (expected):', str(e))
        # emulate worker policy: after reaching max, add compensation
        if store3.list_outbox()[0]['attempts'] >= max_attempts:
            store3.add_compensation(ev['appointment_id'])
            print('Compensation scheduled')
            break
# ensure compensation event exists
out = store3.list_outbox()
assert any(e['type']=='cancel_appointment' for e in out), 'Compensation event not scheduled'
print('PASS: compensation scheduled after repeated failures')

print('\n=== Verification successful: core flows behave as expected (idempotency, outbox, retry/compensation) ===\n')
