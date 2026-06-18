"""
Shared utility functions for Wellspring Clinic Management System.
"""
from typing import Optional


def get_client_ip(request) -> str:
    """
    Extract client IP address from request.

    Handles X-Forwarded-For header for requests behind reverse proxies.
    Always returns the leftmost (client) IP from the forwarded chain.
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '127.0.0.1')
