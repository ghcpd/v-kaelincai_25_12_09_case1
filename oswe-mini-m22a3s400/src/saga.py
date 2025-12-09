from typing import Callable
from .app import get_appointment, cancel_appointment, list_outbox

class SagaManager:
    def __init__(self, dispatcher: Callable[[dict], bool]):
        self.dispatcher = dispatcher

    def run_confirmation(self, appt_id: str):
        appt = get_appointment(appt_id)
        if not appt:
            return False
        success = self.dispatcher(appt)
        if not success:
            # compensation
            cancel_appointment(appt_id)
            return False
        return True

    def deliver_outbox(self):
        out = list_outbox()
        results = []
        for item in out:
            if item['status'] != 'DELIVERED':
                ok = self.dispatcher({'id': item['appt_id']})
                if ok:
                    item['status'] = 'DELIVERED'
                    results.append((item['id'], 'delivered'))
                else:
                    results.append((item['id'], 'failed'))
        return results
