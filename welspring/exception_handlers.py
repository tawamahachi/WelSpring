"""
Custom exception handlers for Wellspring Clinic Management System.
Provides secure error handling that doesn't expose sensitive information.
"""

import logging

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("welspring")


def custom_exception_handler(exc, context):
    """
    Custom exception handler that:
    1. Logs errors for debugging
    2. Returns sanitized error messages to clients
    3. Never exposes stack traces or sensitive information
    """
    # Call REST framework's default exception handler first
    response = exception_handler(exc, context)

    # Get request information for logging
    request = context.get("request")
    view = context.get("view")

    # Log the exception details (for debugging)
    logger.error(
        f"Exception in {view.__class__.__name__ if view else 'Unknown'}: "
        f"{exc.__class__.__name__}: {str(exc)}",
        exc_info=True,
        extra={
            "request_path": request.path if request else "Unknown",
            "request_method": request.method if request else "Unknown",
            "user": (
                str(request.user)
                if request and hasattr(request, "user")
                else "Anonymous"
            ),
        },
    )

    if response is not None:
        # Customize the response data
        response.data = sanitize_error_response(
            response.data, exc, response.status_code
        )
        return response

    # Handle unhandled exceptions
    return handle_unhandled_exception(exc)


def sanitize_error_response(data, exc, status_code):
    """
    Sanitize error response to remove sensitive information.
    """
    # Standard error response format
    error_response = {
        "success": False,
        "error": {
            "code": get_error_code(status_code),
            "message": get_safe_error_message(exc, status_code),
        },
    }

    # Include validation details for 400 errors (but sanitize them)
    if status_code == 400 and isinstance(data, dict):
        # Filter out any sensitive field errors
        safe_details = {}
        sensitive_fields = {"password", "token", "secret", "key", "api_key"}

        for field, errors in data.items():
            if field.lower() not in sensitive_fields:
                if isinstance(errors, list):
                    safe_details[field] = [str(e) for e in errors]
                else:
                    safe_details[field] = str(errors)

        if safe_details:
            error_response["error"]["details"] = safe_details

    return error_response


def get_error_code(status_code):
    """
    Get a standardized error code from HTTP status code.
    """
    error_codes = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "CONFLICT",
        413: "PAYLOAD_TOO_LARGE",
        429: "RATE_LIMIT_EXCEEDED",
        500: "INTERNAL_ERROR",
        502: "BAD_GATEWAY",
        503: "SERVICE_UNAVAILABLE",
    }
    return error_codes.get(status_code, "ERROR")


def get_safe_error_message(exc, status_code):
    """
    Get a safe error message that doesn't expose sensitive information.
    """
    # Generic safe messages based on status code
    safe_messages = {
        400: "Invalid request. Please check your input and try again.",
        401: "Authentication required. Please log in.",
        403: "You do not have permission to perform this action.",
        404: "The requested resource was not found.",
        405: "This method is not allowed for this resource.",
        409: "A conflict occurred. The resource may already exist.",
        413: "Request payload is too large.",
        429: "Too many requests. Please try again later.",
        500: "An internal error occurred. Please try again later.",
        502: "Bad gateway. Please try again later.",
        503: "Service temporarily unavailable. Please try again later.",
    }

    # In debug mode, show more details
    if settings.DEBUG:
        return str(exc)

    # In production, return safe generic message
    return safe_messages.get(status_code, "An error occurred. Please try again.")


def handle_unhandled_exception(exc):
    """
    Handle exceptions that weren't caught by DRF's default handler.
    """
    # Log the unhandled exception
    logger.exception(f"Unhandled exception: {exc.__class__.__name__}: {str(exc)}")

    # Determine appropriate status code
    if isinstance(exc, PermissionDenied):
        status_code = status.HTTP_403_FORBIDDEN
        message = "You do not have permission to perform this action."
    elif isinstance(exc, Http404):
        status_code = status.HTTP_404_NOT_FOUND
        message = "The requested resource was not found."
    elif isinstance(exc, ValidationError):
        status_code = status.HTTP_400_BAD_REQUEST
        message = "Invalid input provided."
    else:
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        message = "An internal error occurred. Please try again later."

    # In debug mode, include more details
    if settings.DEBUG:
        message = f"{exc.__class__.__name__}: {str(exc)}"

    return Response(
        {
            "success": False,
            "error": {
                "code": get_error_code(status_code),
                "message": message,
            },
        },
        status=status_code,
    )
