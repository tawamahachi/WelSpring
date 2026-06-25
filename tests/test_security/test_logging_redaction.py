"""
Tests for the PHI/PII log redaction filter (M4 — defense in depth).
"""

import logging

from welspring.logging_filters import RedactPHIFilter, redact


def test_redact_email():
    assert redact("contact john.doe@example.com now") == "contact [redacted-email] now"


def test_redact_zw_national_id():
    assert "[redacted-id]" in redact("patient ID 63-123456A23 on file")
    assert "63-123456A23" not in redact("patient ID 63-123456A23 on file")


def test_redact_phone():
    assert "[redacted-phone]" in redact("call +263771234567 today")


def test_redact_leaves_plain_text_untouched():
    assert (
        redact("Stock check complete — all items above minimum levels")
        == "Stock check complete — all items above minimum levels"
    )


def test_filter_scrubs_log_record():
    f = RedactPHIFilter()
    rec = logging.LogRecord(
        "t", logging.INFO, __file__, 1, "patient a@b.com called", None, None
    )
    assert f.filter(rec) is True
    assert "[redacted-email]" in rec.getMessage()
