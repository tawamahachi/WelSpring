"""
Logging filter that redacts PHI/PII from log records (defense in depth).

Even though the app avoids logging patient data directly, stack traces, audit
lines and third-party logs can incidentally capture identifiers. This filter
scrubs e-mail addresses, Zimbabwe national IDs and phone numbers from the
formatted message before it is written to console/file.
"""

import logging
import re

_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_ZW_NATIONAL_ID = re.compile(r"\b\d{2}-\d{6,7}[A-Z]\d{2}\b")
_PHONE = re.compile(r"(?<![\d-])(?:\+?263|0)\d{8,9}\b")


def redact(text):
    """Return text with e-mails, national IDs and phone numbers masked."""
    if not isinstance(text, str):
        return text
    text = _EMAIL.sub("[redacted-email]", text)
    text = _ZW_NATIONAL_ID.sub("[redacted-id]", text)
    text = _PHONE.sub("[redacted-phone]", text)
    return text


class RedactPHIFilter(logging.Filter):
    """Scrub e-mail addresses, Zimbabwe national IDs and phone numbers from logs."""

    def filter(self, record):
        try:
            if isinstance(record.msg, str):
                record.msg = redact(record.msg)
            if record.args:
                if isinstance(record.args, dict):
                    record.args = {k: redact(v) for k, v in record.args.items()}
                else:
                    record.args = tuple(redact(a) for a in record.args)
        except Exception:
            # Logging must never raise — fall back to the original record.
            pass
        return True
