class MockExternalAPIServer:
    def __init__(self, fail_first=0, always_fail=False, timeout_first=0):
        self.calls = 0
        self.fail_first = fail_first
        self.timeout_first = timeout_first
        self.always_fail = always_fail

    def confirm(self, appointment):
        self.calls += 1
        if self.calls <= self.timeout_first:
            raise TimeoutError('mock timeout')
        if self.always_fail:
            raise RuntimeError('server_failure')
        if self.calls <= self.fail_first:
            raise RuntimeError('transient')
        return {'result': 'ok'}

    def dispatcher(self, payload):
        # used by SagaManager
        try:
            self.confirm(payload)
            return True
        except Exception:
            return False
