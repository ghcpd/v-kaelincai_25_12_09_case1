import logging
from pythonjsonlogger import jsonlogger

logger = logging.getLogger("appointment_service")
logger.setLevel(logging.DEBUG)

handler = logging.StreamHandler()
formatter = jsonlogger.JsonFormatter('%(asctime)s %(levelname)s %(name)s %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

def get_logger():
    # Wrap logger so callers can pass structured fields as keyword args
    class _StructuredLogger:
        def __init__(self, base):
            self._base = base

        def info(self, msg, **kwargs):
            self._base.info(msg, extra=kwargs)

        def warning(self, msg, **kwargs):
            self._base.warning(msg, extra=kwargs)

        def error(self, msg, **kwargs):
            self._base.error(msg, extra=kwargs)

        def debug(self, msg, **kwargs):
            self._base.debug(msg, extra=kwargs)

    return _StructuredLogger(logger)
