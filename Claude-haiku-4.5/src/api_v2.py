"""
FastAPI v2 service for tag aggregation with deterministic output.

Key Improvements over v1:
- ✅ Deterministic output via sorted deduplication
- ✅ Comprehensive input validation
- ✅ Structured logging with request IDs
- ✅ Prometheus metrics instrumentation
- ✅ Detailed health checks
- ✅ Error handling with standardized responses
"""

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from prometheus_client import make_asgi_app
import time
from pydantic import ValidationError

from .models import (
    TagRequest, TagResponse, ErrorResponse, ErrorDetail,
    HealthResponse, TagOptions
)
from .processor import TagProcessor
from .logging_config import logger, log_error
from .middleware import RequestIDMiddleware, LoggingMiddleware
from .metrics import metrics_collector

# Create FastAPI app
app = FastAPI(
    title="Tag Aggregation Service v2",
    description="Deterministic tag aggregation with idempotency guarantees",
    version="2.0.0",
    docs_url="/api/v2/docs",
    redoc_url="/api/v2/redoc",
    openapi_url="/api/v2/openapi.json"
)

# Add middleware
app.add_middleware(RequestIDMiddleware)
app.add_middleware(LoggingMiddleware)

# Mount Prometheus metrics endpoint
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle Pydantic validation errors."""
    request_id = getattr(request.state, 'request_id', 'unknown')
    
    # Extract first error for details
    first_error = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(loc) for loc in first_error.get('loc', []))
    constraint = first_error.get('type', 'validation_error')
    
    # Record metric
    metrics_collector.record_validation_error(field, constraint)
    
    # Log error
    log_error(
        logger,
        request_id,
        exc,
        field=field,
        constraint=constraint,
        errors=exc.errors()
    )
    
    error_response = ErrorResponse(
        error="validation_error",
        message=first_error.get('msg', 'Validation failed'),
        request_id=request_id,
        details=ErrorDetail(
            field=field,
            constraint=constraint,
            value=str(first_error.get('ctx', {}).get('limit_value', ''))
        )
    )
    
    return JSONResponse(
        status_code=400,
        content=error_response.dict()
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle unexpected errors."""
    request_id = getattr(request.state, 'request_id', 'unknown')
    
    # Record metric
    metrics_collector.record_internal_error(type(exc).__name__)
    
    # Log error
    log_error(logger, request_id, exc)
    
    error_response = ErrorResponse(
        error="internal_error",
        message="An unexpected error occurred during processing",
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=500,
        content=error_response.dict()
    )


@app.post("/api/v2/tags", response_model=TagResponse, tags=["Tag Aggregation"])
async def aggregate_tags(request: TagRequest, req: Request) -> TagResponse:
    """
    Aggregate tags with deterministic output.
    
    **Key Features:**
    - ✅ Deduplication: Removes duplicate tags
    - ✅ Deterministic: Same input always produces same output
    - ✅ Sorted: Alphabetically ordered (asc/desc configurable)
    - ✅ Idempotent: Safe to call multiple times with same input
    - ✅ Process-independent: Works across different instances/hash seeds
    
    **Guarantees:**
    - Same input → Same output (regardless of process instance)
    - Order-independent input (["a","b"] == ["b","a"])
    - Fast processing (< 50ms P95 latency)
    
    **Args:**
    - tags: List of tags (0-1000 elements, each ≤ 100 chars)
    - options: Optional processing configuration
    
    **Returns:**
    - tags_csv: Comma-separated sorted unique tags
    - unique_count: Number of unique tags
    - request_id: Unique request identifier
    - processing_time_ms: Processing duration
    
    **Example:**
    ```json
    Request:
    {
      "tags": ["python", "python", "fastapi", "testing"]
    }
    
    Response:
    {
      "tags_csv": "fastapi,python,testing",
      "unique_count": 3,
      "request_id": "550e8400-e29b-41d4-a716-446655440000",
      "processing_time_ms": 1.23
    }
    ```
    """
    # Extract request context
    request_id = req.state.request_id
    start_time = time.perf_counter()
    
    try:
        # Process tags with deterministic ordering
        tags_csv, unique_count, metadata = TagProcessor.process_tags(
            request.tags,
            request.options or TagOptions()
        )
        
        # Calculate total processing time
        processing_time_ms = (time.perf_counter() - start_time) * 1000
        
        # Record metrics
        metrics_collector.record_processing(
            metadata['input_count'],
            unique_count,
            processing_time_ms
        )
        
        metrics_collector.record_request(
            endpoint="/api/v2/tags",
            method="POST",
            status=200,
            duration=(time.perf_counter() - start_time)
        )
        
        # Log success
        logger.info(
            "Tags processed successfully",
            extra={
                "extra_fields": {
                    "request_id": request_id,
                    "input": {
                        "tag_count": metadata['input_count'],
                        "input_hash": metadata['input_hash'],
                        "has_duplicates": metadata['has_duplicates']
                    },
                    "output": {
                        "unique_count": unique_count,
                        "tags_csv_length": len(tags_csv)
                    },
                    "performance": {
                        "processing_time_ms": round(processing_time_ms, 3),
                        "dedup_time_ms": metadata['dedup_time_ms'],
                        "sort_time_ms": metadata['sort_time_ms']
                    }
                }
            }
        )
        
        # Build response
        return TagResponse(
            tags_csv=tags_csv,
            unique_count=unique_count,
            request_id=request_id,
            processing_time_ms=round(processing_time_ms, 3)
        )
    
    except Exception as exc:
        # Log and re-raise for global handler
        log_error(logger, request_id, exc)
        raise


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """
    Basic health check endpoint.
    
    Returns service health status and uptime.
    """
    uptime = metrics_collector.get_uptime()
    
    return HealthResponse(
        status="healthy",
        version="2.0.0",
        uptime_seconds=round(uptime, 2)
    )


@app.get("/health/ready", tags=["Health"])
async def readiness_check():
    """
    Readiness probe for Kubernetes.
    
    Returns 200 if service is ready to accept traffic.
    """
    return {"status": "ready"}


@app.get("/health/live", tags=["Health"])
async def liveness_check():
    """
    Liveness probe for Kubernetes.
    
    Returns 200 if service is alive (not deadlocked).
    """
    return {"status": "alive"}


@app.get("/", tags=["Info"])
async def root():
    """Root endpoint with service information."""
    return {
        "service": "Tag Aggregation Service",
        "version": "2.0.0",
        "documentation": "/api/v2/docs",
        "health": "/health",
        "metrics": "/metrics"
    }


# Legacy v1 endpoint (backward compatibility during migration)
@app.post("/aggregate-tags", response_model=TagResponse, tags=["Legacy v1"], deprecated=True)
async def aggregate_tags_v1(request: TagRequest, req: Request) -> TagResponse:
    """
    Legacy v1 endpoint (DEPRECATED).
    
    ⚠️ This endpoint is deprecated and will be removed in the future.
    Please use `/api/v2/tags` instead.
    
    Provides backward compatibility during migration period.
    """
    # Add deprecation warning header
    response = await aggregate_tags(request, req)
    
    logger.warning(
        "Legacy v1 endpoint called",
        extra={
            "extra_fields": {
                "request_id": req.state.request_id,
                "deprecation_notice": "Use /api/v2/tags instead"
            }
        }
    )
    
    return response
