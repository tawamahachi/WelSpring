"""
Security validation utilities for input sanitization and validation.
"""
import re
import html
import logging
from django.core.exceptions import ValidationError
from rest_framework import serializers

logger = logging.getLogger('welspring')


class InputSanitizationMixin:
    """
    Mixin for DRF serializers that provides input sanitization.
    Helps prevent XSS and injection attacks.
    """
    
    # Fields that should be sanitized (override in subclass if needed)
    SANITIZE_FIELDS = []
    
    # Fields that should NOT be sanitized (e.g., passwords)
    EXCLUDE_SANITIZE_FIELDS = ['password', 'password1', 'password2', 'old_password', 'new_password']
    
    def to_internal_value(self, data):
        """Sanitize input data before validation."""
        if isinstance(data, dict):
            data = self._sanitize_dict(data)
        return super().to_internal_value(data)
    
    def _sanitize_dict(self, data):
        """Recursively sanitize dictionary values."""
        sanitized = {}
        for key, value in data.items():
            if key in self.EXCLUDE_SANITIZE_FIELDS:
                sanitized[key] = value
            elif isinstance(value, str):
                sanitized[key] = self._sanitize_string(value)
            elif isinstance(value, dict):
                sanitized[key] = self._sanitize_dict(value)
            elif isinstance(value, list):
                sanitized[key] = [
                    self._sanitize_string(v) if isinstance(v, str) else v
                    for v in value
                ]
            else:
                sanitized[key] = value
        return sanitized
    
    def _sanitize_string(self, value):
        """Sanitize a single string value."""
        if not value:
            return value
        
        # HTML escape to prevent XSS
        value = html.escape(value)
        
        # Remove null bytes
        value = value.replace('\x00', '')
        
        # Strip excessive whitespace
        value = ' '.join(value.split())
        
        return value


class StrictValidationMixin:
    """
    Mixin that provides stricter validation for common field types.
    """
    
    # Common dangerous patterns
    DANGEROUS_PATTERNS = [
        r'<script',
        r'javascript:',
        r'on\w+\s*=',
        r'data:text/html',
        r'vbscript:',
    ]
    
    def validate(self, attrs):
        """Run additional security validations."""
        attrs = super().validate(attrs)
        
        for field_name, value in attrs.items():
            if isinstance(value, str):
                self._check_dangerous_content(field_name, value)
        
        return attrs
    
    def _check_dangerous_content(self, field_name, value):
        """Check for dangerous content patterns."""
        value_lower = value.lower()
        
        for pattern in self.DANGEROUS_PATTERNS:
            if re.search(pattern, value_lower, re.IGNORECASE):
                logger.warning(
                    f"Dangerous content detected in field '{field_name}': "
                    f"Pattern '{pattern}' matched"
                )
                raise serializers.ValidationError({
                    field_name: 'Invalid content detected'
                })


def validate_phone_number(value):
    """
    Validate phone number format.
    Accepts international format with optional + prefix.
    """
    if not value:
        return value
    
    # Remove spaces and dashes
    cleaned = re.sub(r'[\s\-\(\)]', '', value)
    
    # Check for valid format
    if not re.match(r'^\+?[0-9]{7,15}$', cleaned):
        raise ValidationError('Invalid phone number format')
    
    return cleaned


def validate_email_strict(value):
    """
    Stricter email validation than Django's default.
    """
    if not value:
        return value
    
    # Basic format check
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(email_pattern, value):
        raise ValidationError('Invalid email format')
    
    # Check for suspicious patterns
    suspicious_patterns = [
        r'\.\.+',  # Multiple dots
        r'@\.',    # @ followed by dot
        r'\.\@',   # Dot before @
    ]
    
    for pattern in suspicious_patterns:
        if re.search(pattern, value):
            raise ValidationError('Invalid email format')
    
    return value.lower()


def validate_national_id(value):
    """
    Validate Zimbabwe National ID format.
    Format: XX-XXXXXXX-X-XX (where X is alphanumeric)
    """
    if not value:
        return value
    
    # Remove spaces
    cleaned = value.replace(' ', '').upper()
    
    # Check format
    pattern = r'^[0-9]{2}-[0-9]{6,7}[A-Z][0-9]{2}$'
    if not re.match(pattern, cleaned):
        raise ValidationError(
            'Invalid National ID format. Expected format: XX-XXXXXXX-X-XX'
        )
    
    return cleaned


def sanitize_filename(filename):
    """
    Sanitize uploaded file names to prevent path traversal attacks.
    """
    if not filename:
        return filename
    
    # Remove path components
    filename = filename.replace('\\', '/').split('/')[-1]
    
    # Remove dangerous characters
    filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', filename)
    
    # Limit length
    if len(filename) > 255:
        name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
        filename = name[:255-len(ext)-1] + '.' + ext if ext else name[:255]
    
    return filename


def validate_file_extension(value, allowed_extensions):
    """
    Validate file extension against allowed list.
    """
    if not value:
        return value
    
    ext = value.name.rsplit('.', 1)[-1].lower() if '.' in value.name else ''
    
    if ext not in allowed_extensions:
        raise ValidationError(
            f'Invalid file type. Allowed types: {", ".join(allowed_extensions)}'
        )
    
    return value


class SecureFileField(serializers.FileField):
    """
    Secure file field that validates file type and size.
    """
    
    # Default allowed extensions
    ALLOWED_EXTENSIONS = ['pdf', 'jpg', 'jpeg', 'png', 'gif', 'doc', 'docx', 'xls', 'xlsx']
    
    # Maximum file size in bytes (default 5MB)
    MAX_SIZE = 5 * 1024 * 1024
    
    def __init__(self, *args, allowed_extensions=None, max_size=None, **kwargs):
        self.allowed_extensions = allowed_extensions or self.ALLOWED_EXTENSIONS
        self.max_size = max_size or self.MAX_SIZE
        super().__init__(*args, **kwargs)
    
    def to_internal_value(self, data):
        data = super().to_internal_value(data)
        
        # Validate extension
        validate_file_extension(data, self.allowed_extensions)
        
        # Validate size
        if data.size > self.max_size:
            raise serializers.ValidationError(
                f'File too large. Maximum size is {self.max_size // (1024 * 1024)}MB'
            )
        
        # Sanitize filename
        data.name = sanitize_filename(data.name)
        
        return data
