"""
Custom security middleware for Wellspring Clinic Management System.
"""

import logging
import time
from collections import defaultdict

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect
from django.utils.deprecation import MiddlewareMixin

from welspring.utils import get_client_ip

logger = logging.getLogger("welspring")


class RateLimitMiddleware(MiddlewareMixin):
    """
    Rate limiting middleware to prevent brute force and DDoS attacks.

    Uses a sliding window algorithm with different limits for:
    - Login attempts: 5 per minute
    - API requests: 100 per minute
    - General requests: 200 per minute
    """

    # Rate limit configurations (requests, window in seconds)
    RATE_LIMITS = {
        "login": (5, 60),  # 5 attempts per minute
        "api": (100, 60),  # 100 requests per minute
        "general": (200, 60),  # 200 requests per minute
    }

    # Paths that require stricter rate limiting
    SENSITIVE_PATHS = [
        "/api/auth/login/",
        "/api/auth/password/",
        "/accounts/login/",
    ]

    def process_request(self, request):
        """Check rate limits before processing request."""
        if settings.DEBUG and getattr(settings, "DISABLE_RATE_LIMITING", False):
            return None

        client_ip = get_client_ip(request)
        path = request.path

        # Determine rate limit category
        if any(path.startswith(p) for p in self.SENSITIVE_PATHS):
            category = "login"
        elif path.startswith("/api/"):
            category = "api"
        else:
            category = "general"

        max_requests, window = self.RATE_LIMITS[category]

        # Create cache key
        cache_key = f"rate_limit:{category}:{client_ip}"

        # Get current request count
        request_data = cache.get(cache_key, {"count": 0, "start_time": time.time()})

        current_time = time.time()
        elapsed = current_time - request_data["start_time"]

        # Reset window if expired
        if elapsed > window:
            request_data = {"count": 1, "start_time": current_time}
        else:
            request_data["count"] += 1

        # Store updated count
        cache.set(cache_key, request_data, timeout=window)

        # Check if over limit
        if request_data["count"] > max_requests:
            logger.warning(
                f"Rate limit exceeded for {client_ip} on {category} "
                f"({request_data['count']} requests)"
            )

            # Return appropriate error response
            if path.startswith("/api/"):
                return JsonResponse(
                    {
                        "error": "Rate limit exceeded",
                        "detail": f"Too many requests. Please try again in {int(window - elapsed)} seconds.",
                        "retry_after": int(window - elapsed),
                    },
                    status=429,
                )
            else:
                return HttpResponseForbidden(
                    "Rate limit exceeded. Please try again later."
                )

        # Add rate limit headers to response
        request._rate_limit_remaining = max_requests - request_data["count"]
        request._rate_limit_reset = int(request_data["start_time"] + window)

        return None

    def process_response(self, request, response):
        """Add rate limit headers to response."""
        if hasattr(request, "_rate_limit_remaining"):
            response["X-RateLimit-Remaining"] = request._rate_limit_remaining
            response["X-RateLimit-Reset"] = request._rate_limit_reset
        return response


class PasswordExpiryMiddleware(MiddlewareMixin):
    """
    Middleware to force users to change their password if it has expired.
    Exempts the change-password URL and logout URL to prevent redirect loops.
    """

    EXEMPT_PATHS = [
        "/accounts/change-password/",
        "/accounts/logout/",
        "/api/auth/password/",
        "/api/auth/logout/",
    ]

    def process_request(self, request):
        if not request.user.is_authenticated:
            return None

        # Check if password has expired
        if getattr(request.user, "is_password_expired", lambda: False)():
            # Skip redirect if already on an exempt path
            if not any(request.path.startswith(path) for path in self.EXEMPT_PATHS):
                # For API requests, return 403
                if request.path.startswith("/api/"):
                    return JsonResponse(
                        {
                            "error": "Password expired",
                            "detail": "Your password has expired. Please change it.",
                        },
                        status=403,
                    )

                # For frontend requests, send the user to the change-password page
                # (an EXEMPT_PATHS entry, so no redirect loop). The user stays
                # logged in and can set a new password to continue.
                from django.contrib import messages

                messages.warning(
                    request,
                    "Your password has expired. Please set a new password to continue.",
                )
                return redirect("change_password")

        return None


class SecurityHeadersMiddleware(MiddlewareMixin):
    """
    Middleware to add comprehensive security headers to all responses.
    """

    def process_response(self, request, response):
        """Add security headers to response."""

        # Content Security Policy
        # All JS/CSS is now self-hosted (see static/vendor/), so no external script
        # or style origins are allow-listed. Only Google Fonts remains external.
        # 'unsafe-inline' is still required (inline <style>/<script> and Alpine handlers
        # in templates); 'unsafe-eval' is required by Alpine.js expression evaluation.
        # Removing those would need vendored Google Fonts + the Alpine CSP build.
        csp_directives = [
            "default-src 'self'",
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
            "font-src 'self' https://fonts.gstatic.com",
            "img-src 'self' data:",
            "connect-src 'self'",
            "frame-ancestors 'self'",
            "base-uri 'self'",
            "form-action 'self'",
        ]

        # Only apply strict CSP in production
        if not settings.DEBUG:
            response["Content-Security-Policy"] = "; ".join(csp_directives)

        # Other security headers (apply in all environments)
        response["X-Content-Type-Options"] = "nosniff"
        response["X-Frame-Options"] = "DENY"
        response["X-XSS-Protection"] = "1; mode=block"
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Permissions Policy (formerly Feature Policy)
        response["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), "
            "payment=(), usb=(), magnetometer=(), gyroscope=()"
        )

        return response


class RequestSizeLimitMiddleware(MiddlewareMixin):
    """
    Middleware to limit request body size to prevent memory exhaustion attacks.
    """

    # Maximum request body size (10MB by default)
    MAX_REQUEST_SIZE = getattr(settings, "MAX_REQUEST_SIZE", 10 * 1024 * 1024)

    def process_request(self, request):
        """Check request body size."""
        content_length = request.META.get("CONTENT_LENGTH")

        if content_length:
            try:
                content_length = int(content_length)
                if content_length > self.MAX_REQUEST_SIZE:
                    logger.warning(
                        f"Request size limit exceeded: {content_length} bytes "
                        f"from {get_client_ip(request)}"
                    )
                    return JsonResponse(
                        {
                            "error": "Request too large",
                            "detail": f"Maximum request size is {self.MAX_REQUEST_SIZE // (1024 * 1024)}MB",
                        },
                        status=413,
                    )
            except (ValueError, TypeError):
                pass

        return None


class AuditLoggingMiddleware(MiddlewareMixin):
    """
    Persistent audit trail for access to Protected Health Information (PHI).

    Required for POPIA / Zimbabwe Data Protection Act / HIPAA §164.312(b): every
    access to a patient/clinical/billing record — including *views* (GET) as well as
    create/update/delete — is recorded to the ``AuditLog`` table (who, what, when, IP).

    Note: persistence relies on ``request.user`` being set, which is the case for the
    session-authenticated server-rendered frontend (the way clinic staff use the system)
    and the Django admin. Stateless JWT-only API clients are not session-bound, so for
    those the row is recorded as anonymous; tighten via a DRF-level hook if direct API
    integrations are added later.
    """

    # PHI-bearing API path prefixes that must be audited.
    AUDIT_PATHS = [
        "/api/patients/",
        "/api/emr/",
        "/api/billing/",
        "/api/appointments/",
        "/api/services/",
    ]

    # HTTP method -> AuditLog action
    METHOD_ACTION = {
        "GET": "view",
        "HEAD": "view",
        "POST": "create",
        "PUT": "update",
        "PATCH": "update",
        "DELETE": "delete",
    }

    def process_response(self, request, response):
        """Write an AuditLog row for authenticated access to PHI endpoints."""
        try:
            path = request.path
            method = request.method

            if method not in self.METHOD_ACTION:
                return response
            if not any(path.startswith(p) for p in self.AUDIT_PATHS):
                return response

            user = getattr(request, "user", None)
            is_auth = bool(user and user.is_authenticated)

            # Always emit a log line (cheap, useful for SIEM / file-based review).
            username = user.username if is_auth else "anonymous"
            logger.info(
                f"AUDIT: {method} {path} by {username} "
                f"from {get_client_ip(request)} - Status: {response.status_code}"
            )

            # Persist a durable audit row for authenticated PHI access.
            if is_auth:
                resource_type, resource_id = self._parse_resource(path)
                from apps.accounts.models import AuditLog

                AuditLog.objects.create(
                    user=user,
                    action=self.METHOD_ACTION[method],
                    resource_type=resource_type,
                    resource_id=resource_id,
                    details={
                        "path": path,
                        "method": method,
                        "status": response.status_code,
                    },
                    ip_address=get_client_ip(request),
                    user_agent=request.META.get("HTTP_USER_AGENT", ""),
                )
        except Exception:
            # Auditing must never break a request; failures are logged, not raised.
            logger.exception("Failed to write audit log entry")

        return response

    @staticmethod
    def _parse_resource(path):
        """Derive (resource_type, resource_id) from an API path.

        e.g. '/api/patients/patients/<uuid>/'  -> ('patients/patients', '<uuid>')
             '/api/emr/visits/'                 -> ('emr/visits', '')
        """
        segments = [s for s in path.split("/") if s and s != "api"]
        resource_type = "/".join(segments[:2])
        resource_id = ""
        # The last meaningful segment is treated as an id if it isn't an action verb.
        if len(segments) >= 3:
            candidate = segments[2]
            if candidate not in (
                "",
                "stats",
                "search",
                "summary",
                "pending",
                "overdue",
            ):
                resource_id = candidate
        return resource_type[:100], resource_id[:255]
