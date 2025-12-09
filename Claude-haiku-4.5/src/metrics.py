"""Prometheus metrics instrumentation."""

from prometheus_client import Counter, Histogram, Gauge
import time

# Request metrics
request_total = Counter(
    'api_requests_total',
    'Total API requests',
    ['endpoint', 'method', 'status']
)

request_duration = Histogram(
    'api_request_duration_seconds',
    'Request duration in seconds',
    ['endpoint', 'method']
)

validation_errors = Counter(
    'api_validation_errors_total',
    'Total validation errors',
    ['field', 'constraint']
)

# Business metrics
tags_processed_total = Counter(
    'tags_processed_total',
    'Total number of tags processed (before deduplication)'
)

unique_tags_total = Counter(
    'unique_tags_total',
    'Total number of unique tags returned'
)

duplicates_removed_total = Counter(
    'duplicates_removed_total',
    'Total number of duplicate tags removed'
)

unique_tags_histogram = Histogram(
    'unique_tags_count',
    'Distribution of unique tag counts per request',
    buckets=[1, 5, 10, 25, 50, 100, 250, 500, 1000]
)

processing_time_histogram = Histogram(
    'processing_time_ms',
    'Distribution of tag processing time in milliseconds',
    buckets=[0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 25.0, 50.0, 100.0]
)

# Service health metrics
service_uptime = Gauge(
    'service_uptime_seconds',
    'Service uptime in seconds'
)

# Error metrics
internal_errors = Counter(
    'internal_errors_total',
    'Total internal server errors',
    ['error_type']
)


class MetricsCollector:
    """Helper class for collecting metrics."""
    
    def __init__(self):
        self.start_time = time.time()
    
    def record_request(self, endpoint: str, method: str, status: int, duration: float):
        """Record a completed request."""
        request_total.labels(endpoint=endpoint, method=method, status=str(status)).inc()
        request_duration.labels(endpoint=endpoint, method=method).observe(duration)
    
    def record_validation_error(self, field: str, constraint: str):
        """Record a validation error."""
        validation_errors.labels(field=field, constraint=constraint).inc()
    
    def record_processing(self, input_count: int, unique_count: int, processing_time_ms: float):
        """Record tag processing metrics."""
        tags_processed_total.inc(input_count)
        unique_tags_total.inc(unique_count)
        duplicates_removed_total.inc(input_count - unique_count)
        unique_tags_histogram.observe(unique_count)
        processing_time_histogram.observe(processing_time_ms)
    
    def record_internal_error(self, error_type: str):
        """Record an internal error."""
        internal_errors.labels(error_type=error_type).inc()
    
    def get_uptime(self) -> float:
        """Get service uptime in seconds."""
        uptime = time.time() - self.start_time
        service_uptime.set(uptime)
        return uptime


# Global metrics collector
metrics_collector = MetricsCollector()
