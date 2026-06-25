"""
Correlation ID middleware for request tracing.
Adds a unique X-Request-ID to each request for end-to-end tracing through logs.
"""

import contextvars
import logging
import uuid

from django.utils.deprecation import MiddlewareMixin

# Thread-safe storage for the current request's correlation ID
_correlation_id: contextvars.ContextVar[str] = contextvars.ContextVar(
    "correlation_id", default="-"
)


def get_correlation_id() -> str:
    """Get the current request's correlation ID."""
    return _correlation_id.get("-")


class CorrelationIdFilter(logging.Filter):
    """Logging filter that injects correlation_id into all log records."""

    def filter(self, record):
        record.correlation_id = get_correlation_id()
        return True


class CorrelationIdMiddleware(MiddlewareMixin):
    """
    Middleware that assigns a unique correlation ID to each request.

    - Uses the incoming X-Request-ID header if present (from a reverse proxy).
    - Otherwise generates a new UUID4.
    - Stores it in contextvars for access throughout the request lifecycle.
    - Adds X-Request-ID to the response headers.
    """

    HEADER_NAME = "HTTP_X_REQUEST_ID"
    RESPONSE_HEADER = "X-Request-ID"

    def process_request(self, request):
        correlation_id = request.META.get(self.HEADER_NAME, str(uuid.uuid4()))
        _correlation_id.set(correlation_id)
        request.correlation_id = correlation_id

    def process_response(self, request, response):
        correlation_id = getattr(request, "correlation_id", get_correlation_id())
        response[self.RESPONSE_HEADER] = correlation_id
        return response
