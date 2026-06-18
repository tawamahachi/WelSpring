"""
Tests for security middleware, exception handlers, and validators.
"""
import pytest
from django.test import RequestFactory, override_settings
from django.http import HttpResponse
from rest_framework import status

from welspring.middleware import (
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    RequestSizeLimitMiddleware,
    SQLInjectionProtectionMiddleware,
)
from welspring.validators import (
    validate_phone_number,
    validate_email_strict,
    validate_national_id,
    sanitize_filename,
    InputSanitizationMixin,
    StrictValidationMixin,
)
from django.core.exceptions import ValidationError


class TestSQLInjectionMiddleware:
    """Tests for SQL injection detection middleware."""

    @pytest.fixture
    def middleware(self):
        return SQLInjectionProtectionMiddleware(get_response=lambda r: HttpResponse())

    @pytest.fixture
    def rf(self):
        return RequestFactory()

    @pytest.mark.parametrize(
        "payload",
        [
            "'; DROP TABLE users;--",
            "' OR '1'='1",
            "' UNION SELECT * FROM users--",
            "admin'--",
            "1=1",
        ],
    )
    def test_blocks_sql_injection_in_get(self, middleware, rf, payload):
        request = rf.get("/api/patients/", {"search": payload})
        response = middleware.process_request(request)
        assert response is not None
        assert response.status_code == 400

    def test_allows_normal_query(self, middleware, rf):
        request = rf.get("/api/patients/", {"search": "John Doe"})
        response = middleware.process_request(request)
        assert response is None  # Passes through


class TestSecurityHeadersMiddleware:
    """Tests for security headers."""

    @pytest.fixture
    def middleware(self):
        return SecurityHeadersMiddleware(get_response=lambda r: HttpResponse())

    @pytest.fixture
    def rf(self):
        return RequestFactory()

    def test_adds_security_headers(self, middleware, rf):
        request = rf.get("/")
        response = middleware.process_response(request, HttpResponse())
        assert response["X-Content-Type-Options"] == "nosniff"
        assert response["X-Frame-Options"] == "DENY"
        assert response["X-XSS-Protection"] == "1; mode=block"
        assert response["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert "Permissions-Policy" in response

    @override_settings(DEBUG=False)
    def test_adds_csp_in_production(self, middleware, rf):
        request = rf.get("/")
        response = middleware.process_response(request, HttpResponse())
        assert "Content-Security-Policy" in response


class TestRequestSizeLimitMiddleware:
    """Tests for request size limiting."""

    @pytest.fixture
    def middleware(self):
        return RequestSizeLimitMiddleware(get_response=lambda r: HttpResponse())

    @pytest.fixture
    def rf(self):
        return RequestFactory()

    def test_blocks_oversized_request(self, middleware, rf):
        request = rf.post("/api/patients/", content_type="application/json")
        request.META["CONTENT_LENGTH"] = str(100 * 1024 * 1024)  # 100MB
        response = middleware.process_request(request)
        assert response is not None
        assert response.status_code == 413

    def test_allows_normal_request(self, middleware, rf):
        request = rf.post("/api/patients/", content_type="application/json")
        request.META["CONTENT_LENGTH"] = str(1024)  # 1KB
        response = middleware.process_request(request)
        assert response is None


class TestValidators:
    """Tests for input validation functions."""

    # ── Phone number ──

    def test_valid_phone(self):
        assert validate_phone_number("+263771234567") == "+263771234567"

    def test_valid_phone_with_spaces(self):
        result = validate_phone_number("+263 77 123 4567")
        assert result == "+263771234567"

    def test_invalid_phone(self):
        with pytest.raises(ValidationError):
            validate_phone_number("notaphone")

    def test_empty_phone_passes(self):
        assert validate_phone_number("") == ""

    # ── Email ──

    def test_valid_email(self):
        result = validate_email_strict("user@example.com")
        assert result == "user@example.com"

    def test_email_lowercase(self):
        result = validate_email_strict("User@Example.COM")
        assert result == "user@example.com"

    def test_invalid_email_format(self):
        with pytest.raises(ValidationError):
            validate_email_strict("not-an-email")

    def test_email_double_dots(self):
        with pytest.raises(ValidationError):
            validate_email_strict("user@example..com")

    # ── National ID ──

    def test_valid_national_id(self):
        result = validate_national_id("63-123456A23")
        assert result == "63-123456A23"

    def test_invalid_national_id(self):
        with pytest.raises(ValidationError):
            validate_national_id("INVALID-ID")

    def test_empty_national_id_passes(self):
        assert validate_national_id("") == ""

    # ── Filename sanitization ──

    def test_sanitize_normal_filename(self):
        assert sanitize_filename("report.pdf") == "report.pdf"

    def test_sanitize_path_traversal(self):
        result = sanitize_filename("../../etc/passwd")
        assert ".." not in result
        assert result == "passwd"

    def test_sanitize_windows_path(self):
        result = sanitize_filename("C:\\Users\\hack\\file.exe")
        assert result == "file.exe"

    def test_sanitize_removes_null_bytes(self):
        result = sanitize_filename("file\x00.pdf")
        assert "\x00" not in result

    def test_sanitize_long_filename(self):
        long_name = "a" * 300 + ".pdf"
        result = sanitize_filename(long_name)
        assert len(result) <= 255


class TestInputSanitizationMixin:
    """Tests for XSS sanitization mixin."""

    def test_sanitizes_html(self):
        from rest_framework import serializers

        class TestSerializer(InputSanitizationMixin, serializers.Serializer):
            name = serializers.CharField()

        s = TestSerializer(data={"name": '<script>alert("xss")</script>'})
        s.is_valid()
        assert "<script>" not in s.validated_data.get("name", "")

    def test_preserves_normal_text(self):
        from rest_framework import serializers

        class TestSerializer(InputSanitizationMixin, serializers.Serializer):
            name = serializers.CharField()

        s = TestSerializer(data={"name": "John Doe"})
        s.is_valid()
        assert s.validated_data["name"] == "John Doe"

    def test_excludes_password_fields(self):
        from rest_framework import serializers

        class TestSerializer(InputSanitizationMixin, serializers.Serializer):
            password = serializers.CharField()

        s = TestSerializer(data={"password": "<special>chars"})
        s.is_valid()
        # Password should NOT be sanitized
        assert s.validated_data["password"] == "<special>chars"


class TestStrictValidationMixin:
    """Tests for dangerous content detection."""

    def test_blocks_script_tags(self):
        from rest_framework import serializers

        class TestSerializer(StrictValidationMixin, serializers.Serializer):
            name = serializers.CharField()

        s = TestSerializer(data={"name": '<script>alert("xss")</script>'})
        assert s.is_valid() is False

    def test_blocks_javascript_uri(self):
        from rest_framework import serializers

        class TestSerializer(StrictValidationMixin, serializers.Serializer):
            url = serializers.CharField()

        s = TestSerializer(data={"url": "javascript:alert(1)"})
        assert s.is_valid() is False

    def test_allows_normal_content(self):
        from rest_framework import serializers

        class TestSerializer(StrictValidationMixin, serializers.Serializer):
            name = serializers.CharField()

        s = TestSerializer(data={"name": "Normal patient name"})
        assert s.is_valid() is True


@pytest.mark.django_db
class TestExceptionHandler:
    """Tests for custom exception handler."""

    def test_404_returns_sanitized_response(self, doctor_client):
        resp = doctor_client.get("/api/patients/00000000-0000-0000-0000-000000000000/")
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_unauthenticated_returns_401_or_403(self, api_client):
        resp = api_client.get("/api/patients/")
        assert resp.status_code in (
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        )
