import time
from typing import Dict

# Behavior map controls how the mock will respond for a given appointment_id
# Example values: 'ok', 'transient_error_n', 'delayed_n', 'permanent_error'
behavior_map: Dict[str, str] = {}

# For testing, populate behavior_map externally from tests

def send_to_calendar(appointment_id: str, payload: dict, timeout: float = 2.0):
    behavior = behavior_map.get(appointment_id, 'ok')

    if behavior == 'ok':
        return {'status': 'confirmed', 'remote_id': f'cal-{appointment_id}'}

    if behavior.startswith('transient_error_'):
        # format: transient_error_N where N is times to fail before success
        # use rsplit to avoid unintended extra splits
        parts = behavior.rsplit('_', 1)
        if len(parts) == 2:
            n = int(parts[1])
        else:
            n = 0
        # decrement and re-write
        if n > 0:
            behavior_map[appointment_id] = f'transient_error_{n-1}'
            raise ConnectionError('transient')
        return {'status': 'confirmed', 'remote_id': f'cal-{appointment_id}'}

    if behavior.startswith('delayed_'):
        # delayed_N where N is seconds to sleep
        _, sec = behavior.split('_')
        sec = int(sec)
        time.sleep(sec)
        return {'status': 'confirmed', 'remote_id': f'cal-{appointment_id}'}

    if behavior == 'permanent_error':
        raise RuntimeError('permanent failure')

    # default
    return {'status': 'confirmed', 'remote_id': f'cal-{appointment_id}'}
