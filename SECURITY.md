# Security Guide for Wellspring Clinic Management System

## Overview

This document outlines the security measures implemented in the Wellspring CMS and provides guidelines for maintaining security in development and production environments.

## Security Measures Implemented

### 1. Rate Limiting & DDoS Prevention

**Middleware:** `welspring.middleware.RateLimitMiddleware`

Rate limits are applied to prevent brute force and DDoS attacks:

| Endpoint Type | Limit | Window |
|--------------|-------|--------|
| Login/Auth | 5 requests | 1 minute |
| API Endpoints | 100 requests | 1 minute |
| General Pages | 200 requests | 1 minute |

Additionally, DRF throttling is configured:
- Anonymous users: 20 requests/minute
- Authenticated users: 100 requests/minute

### 2. Input Validation & Sanitization

**Location:** `welspring/validators.py`

- `InputSanitizationMixin` - Automatically sanitizes string inputs to prevent XSS
- `StrictValidationMixin` - Detects dangerous content patterns
- `validate_phone_number()` - Validates phone number format
- `validate_email_strict()` - Stricter email validation
- `validate_national_id()` - Validates Zimbabwe National ID format
- `SecureFileField` - Validates file uploads for type and size

**Usage in serializers:**
```python
from welspring.validators import InputSanitizationMixin, StrictValidationMixin

class PatientSerializer(InputSanitizationMixin, StrictValidationMixin, serializers.ModelSerializer):
    # Your serializer code
```

### 3. SQL Injection Protection

**Primary controls:** Django ORM parameterized queries + serializer-level validation
(`welspring.validators.StrictValidationMixin` / `InputSanitizationMixin`).

- Django ORM uses parameterized statements (built-in SQLi protection)
- DRF serializers reject dangerous content (e.g. `<script>`, `javascript:` URIs) on JSON input
- No raw SQL queries are used in the codebase

> Note: a legacy `SQLInjectionProtectionMiddleware` blocklist was removed — it never
> inspected JSON request bodies (the actual API surface) and false-positived on
> legitimate clinical text. The serializer-layer validation above is the real control.

### 4. Authentication & Authorization

**Implemented measures:**
- Token-based authentication (DRF TokenAuthentication)
- Session-based authentication with secure cookies
- Role-based access control (Admin, Doctor, Nurse, Receptionist, Pharmacist)
- Permission classes for fine-grained access control
- Login attempt tracking with lockout after failed attempts
- Comprehensive audit logging

**Permission Classes:** `welspring/permissions.py`
- `IsAdmin` - Admin-only access
- `IsDoctor` - Doctor-only access
- `IsDoctorOrNurse` - Clinical staff access
- `CanViewPatientRecords` - Patient record viewing
- `CanEditPatientRecords` - Patient record editing
- `CanPrescribe` - Prescription permissions
- `CanDispenseMedication` - Pharmacy permissions

### 5. Security Headers

**Middleware:** `welspring.middleware.SecurityHeadersMiddleware`

Applied headers:
- `Content-Security-Policy` (production only)
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `X-XSS-Protection: 1; mode=block`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy` (camera, microphone, etc. disabled)

### 6. Error Handling

**Handler:** `welspring/exception_handlers.py`

- Sanitized error responses that don't expose sensitive information
- Stack traces hidden in production
- Comprehensive error logging for debugging
- Generic error messages for clients

### 7. Secure Cookie Configuration

```python
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = True  # Requires HTTPS
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = True     # Requires HTTPS
CSRF_COOKIE_SAMESITE = 'Lax'
```

### 8. Audit Logging

**Middleware:** `welspring.middleware.AuditLoggingMiddleware`

Logs all sensitive operations including:
- Authentication events (login, logout)
- Patient record access
- EMR operations
- Billing operations
- Admin actions

## Production Checklist

Before deploying to production, ensure:

- [ ] `DEBUG=False` in environment
- [ ] Strong `SECRET_KEY` (50+ random characters)
- [ ] `SESSION_COOKIE_SECURE=True`
- [ ] `CSRF_COOKIE_SECURE=True`
- [ ] `ALLOWED_HOSTS` configured correctly
- [ ] `CSRF_TRUSTED_ORIGINS` configured correctly
- [ ] `CORS_ALLOWED_ORIGINS` restricted to frontend domain
- [ ] PostgreSQL database (not SQLite)
- [ ] Redis for caching and Celery
- [ ] HTTPS enabled
- [ ] Sentry configured for error monitoring
- [ ] API documentation restricted to admin users
- [ ] Regular backup schedule configured
- [ ] Log rotation configured

## Environment Variables

**Required for production:**
```bash
SECRET_KEY=<50+ character random string>
DEBUG=False
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com
DATABASE_URL=postgres://user:pass@host:5432/dbname
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
CSRF_TRUSTED_ORIGINS=https://yourdomain.com
CORS_ALLOWED_ORIGINS=https://yourdomain.com
```

## Testing Security

### Manual Testing
1. Test rate limiting by making rapid requests
2. Verify login lockout after failed attempts
3. Check that API docs are protected
4. Verify secure headers using browser dev tools
5. Test input validation with XSS payloads

### Automated Security Scanning
```bash
# Install bandit for Python security scanning
pip install bandit

# Run security scan
bandit -r apps/ welspring/ -ll

# Check for outdated packages
pip-audit
```

## Incident Response

1. **Suspicious Activity Detected:**
   - Check audit logs in `logs/welspring.log`
   - Review login history in admin panel
   - Check rate limit violations

2. **Potential Breach:**
   - Rotate SECRET_KEY immediately
   - Invalidate all tokens (delete from database)
   - Reset all user passwords
   - Review audit logs
   - Notify affected users

3. **DDoS Attack:**
   - Rate limiting should automatically mitigate
   - Consider enabling additional WAF rules
   - Contact hosting provider if needed

## Updating Security

Regularly update dependencies to patch security vulnerabilities:

```bash
# Check for security updates
pip install pip-audit
pip-audit

# Update Django
pip install --upgrade django

# Update all packages
pip install --upgrade -r requirements.txt
```

## Contact

For security concerns, contact the system administrator immediately.
