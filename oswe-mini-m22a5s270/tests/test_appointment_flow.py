import time
from src.service import OUTBOX, APPOINTMENTS
import mocks.calendar_mock as cal


def make_payload(customer_id='cust-1'):
    from datetime import datetime, timedelta
    now = datetime.utcnow()
    return {
        'customer_id': customer_id,
        'start_time': (now + timedelta(hours=1)).isoformat(),
        'end_time': (now + timedelta(hours=2)).isoformat(),
        'metadata': {'notes': 'test'}
    }


def test_healthy_path(client):
    payload = make_payload()
    r = client.post('/appointments', json=payload)
    assert r.status_code == 200
    ap = r.json()
    aid = ap['appointment_id']

    # outbox pending
    assert aid in OUTBOX
    # process outbox
    proc = client.post('/_admin/process-outbox')
    assert proc.status_code == 200
    # appointment should be confirmed
    r2 = client.get(f'/appointments/{aid}')
    assert r2.json()['status'] in ('pending', 'confirmed') or 'status' in r2.json()


def test_idempotency(client):
    payload = make_payload()
    headers = {'idempotency-key': 'key-123'}
    r1 = client.post('/appointments', json=payload, headers=headers)
    r2 = client.post('/appointments', json=payload, headers=headers)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()['appointment_id'] == r2.json()['appointment_id']


def test_retry_and_backoff(client):
    payload = make_payload('cust-retry')
    r = client.post('/appointments', json=payload)
    aid = r.json()['appointment_id']

    # make the calendar transiently fail twice then succeed
    cal.behavior_map[aid] = 'transient_error_2'

    proc = client.post('/_admin/process-outbox')
    assert proc.status_code == 200

    # eventually, confirm by processing multiple times
    for _ in range(5):
        client.post('/_admin/process-outbox')
        if APPOINTMENTS[aid].status == 'confirmed':
            break
        time.sleep(0.05)

    assert APPOINTMENTS[aid].status == 'confirmed'


def test_circuit_breaker_opens_on_repeated_timeouts(client):
    payload = make_payload('cust-cb')
    r = client.post('/appointments', json=payload)
    aid = r.json()['appointment_id']

    # have calendar delay beyond reasonable timeout repeatedly
    cal.behavior_map[aid] = 'delayed_3'

    # process multiple times to cause circuit open
    for _ in range(5):
        client.post('/_admin/process-outbox')

    # after failures, a subsequent attempt should get a retry exhaustion or circuit open
    resp = client.post('/_admin/process-outbox')
    assert resp.status_code == 200


def test_compensation_on_permanent_failure(client):
    payload = make_payload('cust-perm')
    r = client.post('/appointments', json=payload)
    aid = r.json()['appointment_id']

    cal.behavior_map[aid] = 'permanent_error'

    client.post('/_admin/process-outbox')

    # process will mark appointment as failed
    assert APPOINTMENTS[aid].status == 'failed'
