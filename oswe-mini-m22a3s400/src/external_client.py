class ExternalClient:
    def __init__(self, behavior=None):
        # behavior: dict with 'failures_before_success', 'timeout' boolean
        self.behavior = behavior or {}
        self.calls = 0

    def confirm(self, appointment):
        self.calls += 1
        if self.behavior.get('timeout') and self.calls <= self.behavior.get('timeouts',1):
            raise TimeoutError('external_timeout')
        if 'failures_before_success' in self.behavior:
            if self.calls <= self.behavior['failures_before_success']:
                raise RuntimeError('transient_error')
        return {'status': 'ok'}
