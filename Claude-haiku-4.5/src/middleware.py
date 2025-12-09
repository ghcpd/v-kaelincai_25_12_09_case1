"""Middleware for request handling."""

import uuid
import time
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from .logging_config import request_id_var, logger


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Middleware to generate and inject request IDs."""
    
    async def dispatch(self, request: Request, call_next):
        """Process request with unique ID."""
        # Generate unique request ID
        request_id = str(uuid.uuid4())
        
        # Store in context variable
        request_id_var.set(request_id)
        
        # Add to request state
        request.state.request_id = request_id
        request.state.start_time = time.perf_counter()
        
        # Process request
        response = await call_next(request)
        
        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id
        
        # Calculate duration
        duration = time.perf_counter() - request.state.start_time
        response.headers["X-Processing-Time"] = f"{duration:.3f}s"
        
        return response


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for request/response logging."""
    
    async def dispatch(self, request: Request, call_next):
        """Log requests and responses."""
        request_id = getattr(request.state, 'request_id', 'unknown')
        start_time = time.perf_counter()
        
        # Log incoming request
        logger.info(
            f"Incoming request",
            extra={
                "extra_fields": {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "client": request.client.host if request.client else "unknown"
                }
            }
        )
        
        # Process request
        response = await call_next(request)
        
        # Log response
        duration = (time.perf_counter() - start_time) * 1000
        logger.info(
            f"Request completed",
            extra={
                "extra_fields": {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round(duration, 2)
                }
            }
        )
        
        return response
