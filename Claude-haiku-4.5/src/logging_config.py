"""Structured logging configuration."""

import logging
import json
import sys
from datetime import datetime
from typing import Any, Dict
from contextvars import ContextVar

# Context variable for request ID
request_id_var: ContextVar[str] = ContextVar('request_id', default='no-request-id')


class StructuredFormatter(logging.Formatter):
    """JSON formatter for structured logs."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "service": "tag-aggregation-v2",
            "version": "2.0.0",
            "request_id": request_id_var.get(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        
        # Add extra fields from record
        if hasattr(record, 'extra_fields'):
            log_data.update(record.extra_fields)  # type: ignore
        
        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        return json.dumps(log_data)


def setup_logging(log_level: str = "INFO") -> logging.Logger:
    """
    Configure structured logging for the service.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        
    Returns:
        Configured logger instance
    """
    # Create logger
    logger = logging.getLogger("tag_service")
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Remove existing handlers
    logger.handlers.clear()
    
    # Create console handler with structured formatter
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredFormatter())
    logger.addHandler(handler)
    
    # Prevent propagation to root logger
    logger.propagate = False
    
    return logger


def log_request(logger: logging.Logger, request_id: str, **kwargs) -> None:
    """
    Log request with structured fields.
    
    Args:
        logger: Logger instance
        request_id: Unique request identifier
        **kwargs: Additional fields to log
    """
    extra = {"extra_fields": {"request_id": request_id, **kwargs}}
    logger.info("Request processed", extra=extra)


def log_error(logger: logging.Logger, request_id: str, error: Exception, **kwargs) -> None:
    """
    Log error with structured fields.
    
    Args:
        logger: Logger instance
        request_id: Unique request identifier
        error: Exception that occurred
        **kwargs: Additional context
    """
    extra = {
        "extra_fields": {
            "request_id": request_id,
            "error_type": type(error).__name__,
            "error_message": str(error),
            **kwargs
        }
    }
    logger.error(f"Error processing request: {error}", extra=extra, exc_info=True)


# Create default logger
logger = setup_logging()
