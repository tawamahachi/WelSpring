"""
Tests for proxy-aware client IP resolution (L4 — anti-spoofing).
"""

from django.test import RequestFactory, override_settings

from welspring.utils import get_client_ip


def test_xff_ignored_by_default():
    """X-Forwarded-For is spoofable, so it must be ignored unless explicitly trusted."""
    req = RequestFactory().get(
        "/", HTTP_X_FORWARDED_FOR="1.2.3.4", REMOTE_ADDR="10.0.0.1"
    )
    assert get_client_ip(req) == "10.0.0.1"


@override_settings(USE_X_FORWARDED_FOR=True)
def test_xff_trusted_when_enabled():
    req = RequestFactory().get(
        "/", HTTP_X_FORWARDED_FOR="1.2.3.4, 5.6.7.8", REMOTE_ADDR="10.0.0.1"
    )
    assert get_client_ip(req) == "1.2.3.4"


def test_falls_back_to_remote_addr():
    req = RequestFactory().get("/", REMOTE_ADDR="192.168.1.5")
    assert get_client_ip(req) == "192.168.1.5"
