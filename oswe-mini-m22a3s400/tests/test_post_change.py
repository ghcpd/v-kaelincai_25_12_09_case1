import time
import pytest
from src import app
from mocks.api.v2.mock_server import MockExternalAPIServer
from src.saga import SagaManager


def setup_function():
    app.clear_state()


def test_idempotency():
    payload = {'request_id': 'req-200', 'patient_id': 'p-200', 'slot': '2025-12-20T09:00:00Z'}
    r1 = app.create_appointment(payload, idempotency_key='key-1')
    r2 = app.create_appointment(payload, idempotency_key='key-1')
    assert r1['appointment']['id'] == r2['appointment']['id']


def test_retry_with_backoff():
    payload = {'request_id': 'req-201', 'patient_id': 'p-201', 'slot': '2025-12-20T10:00:00Z'}
    res = app.create_appointment(payload, idempotency_key='key-2')
    appt_id = res['appointment']['id']

    # Mock client fails twice then succeeds
    mock = MockExternalAPIServer(fail_first=2)
    saga = SagaManager(dispatcher=mock.dispatcher)

    # Attempt confirmation via confirm_appointment which uses retry/backoff
    succeed = app.confirm_appointment(appt_id, external_client=mock, retries=4, backoff=0.01)
    assert succeed is True
    assert app.get_appointment(appt_id)['status'] == 'CONFIRMED'


def test_timeout_and_circuit_breaker():
    payload = {'request_id': 'req-202', 'patient_id': 'p-202', 'slot': '2025-12-20T11:00:00Z'}
    res = app.create_appointment(payload, idempotency_key='key-3')
    appt_id = res['appointment']['id']

    # Mock times out first 3 times to force circuit breaker
    mock = MockExternalAPIServer(timeout_first=5, always_fail=False)

    # small thresholds so CB trips quickly
    app.CB.failure_threshold = 2
    app.CB.recovery_time = 1

    ok = app.confirm_appointment(appt_id, external_client=mock, retries=2, backoff=0.01)
    assert ok is False
    assert app.get_appointment(appt_id)['status'] == 'PENDING'

    # Circuit should open and subsequent calls should raise quickly
    with pytest.raises(RuntimeError):
        app.create_appointment({'request_id': 'req-203'}, idempotency_key='k-circ')


def test_compensation_saga():
    payload = {'request_id': 'req-300', 'patient_id': 'p-300', 'slot': '2025-12-21T09:00:00Z'}
    res = app.create_appointment(payload, idempotency_key='key-4')
    appt_id = res['appointment']['id']

    # External dispatcher always fails causing compensation
    mock = MockExternalAPIServer(always_fail=True)
    saga = SagaManager(dispatcher=mock.dispatcher)

    ok = saga.run_confirmation(appt_id)
    assert ok is False
    rec = app.get_appointment(appt_id)
    assert rec['status'] == 'CANCELLED'


def test_outbox_delivery_and_reconciliation():
    payload = {'request_id': 'req-400', 'patient_id': 'p-400', 'slot': '2025-12-22T10:00:00Z'}
    res = app.create_appointment(payload, idempotency_key='key-5')
    appt_id = res['appointment']['id']

    # First dispatcher fails to deliver outbox; second pass succeeds
    failing = MockExternalAPIServer(always_fail=True)
    saga_fail = SagaManager(dispatcher=failing.dispatcher)
    results = saga_fail.deliver_outbox()
    assert any(r[1]=='failed' for r in results)

    # Now succeed
    good = MockExternalAPIServer()
    saga_good = SagaManager(dispatcher=good.dispatcher)
    results2 = saga_good.deliver_outbox()
    assert any(r[1]=='delivered' for r in results2)

