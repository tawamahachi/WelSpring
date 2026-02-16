"""
Custom security middleware for Wellspring Clinic Management System.
"""
import time
import logging
from collections import defaultdict
from django.core.cache import cache
from django.http import JsonResponse, HttpResponseForbidden
from django.conf import settings
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger('welspring')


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
        'login': (5, 60),        # 5 attempts per minute
        'api': (100, 60),        # 100 requests per minute
        'general': (200, 60),    # 200 requests per minute
    }
    
    # Paths that require stricter rate limiting
    SENSITIVE_PATHS = [
        '/api/auth/login/',
        '/api/auth/password/',
        '/accounts/login/',
    ]
    
    def process_request(self, request):
        """Check rate limits before processing request."""
        if settings.DEBUG and getattr(settings, 'DISABLE_RATE_LIMITING', False):
            return None
        
        client_ip = self._get_client_ip(request)
        path = request.path
        
        # Determine rate limit category
        if any(path.startswith(p) for p in self.SENSITIVE_PATHS):
            category = 'login'
        elif path.startswith('/api/'):
            category = 'api'
        else:
            category = 'general'
        
        max_requests, window = self.RATE_LIMITS[category]
        
        # Create cache key
        cache_key = f'rate_limit:{category}:{client_ip}'
        
        # Get current request count
        request_data = cache.get(cache_key, {'count': 0, 'start_time': time.time()})
        
        current_time = time.time()
        elapsed = current_time - request_data['start_time']
        
        # Reset window if expired
        if elapsed > window:
            request_data = {'count': 1, 'start_time': current_time}
        else:
            request_data['count'] += 1
        
        # Store updated count
        cache.set(cache_key, request_data, timeout=window)
        
        # Check if over limit
        if request_data['count'] > max_requests:
            logger.warning(
                f"Rate limit exceeded for {client_ip} on {category} "
                f"({request_data['count']} requests)"
            )
            
            # Return appropriate error response
            if path.startswith('/api/'):
                return JsonResponse(
                    {
                        'error': 'Rate limit exceeded',
                        'detail': f'Too many requests. Please try again in {int(window - elapsed)} seconds.',
                        'retry_after': int(window - elapsed)
                    },
                    status=429
                )
            else:
                return HttpResponseForbidden(
                    'Rate limit exceeded. Please try again later.'
                )
        
        # Add rate limit headers to response
        request._rate_limit_remaining = max_requests - request_data['count']
        request._rate_limit_reset = int(request_data['start_time'] + window)
        
        return None
    
    def process_response(self, request, response):
        """Add rate limit headers to response."""
        if hasattr(request, '_rate_limit_remaining'):
            response['X-RateLimit-Remaining'] = request._rate_limit_remaining
            response['X-RateLimit-Reset'] = request._rate_limit_reset
        return response
    
    def _get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0].strip()
        else:
            ip = request.META.get('REMOTE_ADDR', '127.0.0.1')
        return ip


class SecurityHeadersMiddleware(MiddlewareMixin):
    """
    Middleware to add comprehensive security headers to all responses.
    """
    
    def process_response(self, request, response):
        """Add security headers to response."""
        
        # Content Security Policy
        csp_directives = [
            "default-src 'self'",
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.tailwindcss.com https://unpkg.com",
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.tailwindcss.com",
            "font-src 'self' https://fonts.gstatic.com",
            "img-src 'self' data: https:",
            "connect-src 'self'",
            "frame-ancestors 'self'",
            "base-uri 'self'",
            "form-action 'self'",
        ]
        
        # Only apply strict CSP in production
        if not settings.DEBUG:
            response['Content-Security-Policy'] = '; '.join(csp_directives)
        
        # Other security headers (apply in all environments)
        response['X-Content-Type-Options'] = 'nosniff'
        response['X-Frame-Options'] = 'DENY'
        response['X-XSS-Protection'] = '1; mode=block'
        response['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        
        # Permissions Policy (formerly Feature Policy)
        response['Permissions-Policy'] = (
            'camera=(), microphone=(), geolocation=(), '
            'payment=(), usb=(), magnetometer=(), gyroscope=()'
        )
        
        return response


class RequestSizeLimitMiddleware(MiddlewareMixin):
    """
    Middleware to limit request body size to prevent memory exhaustion attacks.
    """
    
    # Maximum request body size (10MB by default)
    MAX_REQUEST_SIZE = getattr(settings, 'MAX_REQUEST_SIZE', 10 * 1024 * 1024)
    
    def process_request(self, request):
        """Check request body size."""
        content_length = request.META.get('CONTENT_LENGTH')
        
        if content_length:
            try:
                content_length = int(content_length)
                if content_length > self.MAX_REQUEST_SIZE:
                    logger.warning(
                        f"Request size limit exceeded: {content_length} bytes "
                        f"from {self._get_client_ip(request)}"
                    )
                    return JsonResponse(
                        {
                            'error': 'Request too large',
                            'detail': f'Maximum request size is {self.MAX_REQUEST_SIZE // (1024 * 1024)}MB'
                        },
                        status=413
                    )
            except (ValueError, TypeError):
                pass
        
        return None
    
    def _get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '127.0.0.1')


class SQLInjectionProtectionMiddleware(MiddlewareMixin):
    """
    Middleware to detect and block potential SQL injection attempts.
    Note: Django's ORM already provides protection, this is an additional layer.
    """
    
    # Common SQL injection patterns
    SQL_PATTERNS = [
        "'; DROP TABLE",
        "'; DELETE FROM",
        "' OR '1'='1",
        "' OR 1=1",
        "'; --",
        "' UNION SELECT",
        "' UNION ALL SELECT",
        "1=1",
        "' AND '1'='1",
        "admin'--",
        "' OR ''='",
        "/**/",
        "EXEC xp_",
        "EXECUTE xp_",
        "CAST(",
        "CONVERT(",
        "DECLARE @",
    ]
    
    def process_request(self, request):
        """Check for SQL injection patterns in request data."""
        # Check GET parameters
        for key, value in request.GET.items():
            if self._contains_sql_injection(value):
                logger.warning(
                    f"Potential SQL injection attempt detected in GET parameter '{key}' "
                    f"from {self._get_client_ip(request)}"
                )
                return JsonResponse(
                    {'error': 'Invalid request', 'detail': 'Request blocked for security reasons'},
                    status=400
                )
        
        # Check POST data
        if request.method == 'POST' and hasattr(request, 'POST'):
            for key, value in request.POST.items():
                if isinstance(value, str) and self._contains_sql_injection(value):
                    logger.warning(
                        f"Potential SQL injection attempt detected in POST parameter '{key}' "
                        f"from {self._get_client_ip(request)}"
                    )
                    return JsonResponse(
                        {'error': 'Invalid request', 'detail': 'Request blocked for security reasons'},
                        status=400
                    )
        
        return None
    
    def _contains_sql_injection(self, value):
        """Check if value contains SQL injection patterns."""
        if not isinstance(value, str):
            return False
        
        value_upper = value.upper()
        for pattern in self.SQL_PATTERNS:
            if pattern.upper() in value_upper:
                return True
        return False
    
    def _get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '127.0.0.1')


class AuditLoggingMiddleware(MiddlewareMixin):
    """
    Middleware to log all sensitive operations for security auditing.
    """
    
    # Paths that should be logged
    AUDIT_PATHS = [
        '/api/auth/',
        '/api/patients/',
        '/api/emr/',
        '/api/billing/',
        '/accounts/',
        '/admin/',
    ]
    
    # HTTP methods to log
    AUDIT_METHODS = ['POST', 'PUT', 'PATCH', 'DELETE']
    
    def process_response(self, request, response):
        """Log sensitive operations."""
        path = request.path
        method = request.method
        
        # Only log if path matches and method is sensitive
        should_log = (
            method in self.AUDIT_METHODS and
            any(path.startswith(p) for p in self.AUDIT_PATHS)
        )
        
        if should_log:
            user = getattr(request, 'user', None)
            username = user.username if user and user.is_authenticated else 'anonymous'
            
            logger.info(
                f"AUDIT: {method} {path} by {username} "
                f"from {self._get_client_ip(request)} - "
                f"Status: {response.status_code}"
            )
        
        return response
    
    def _get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '127.0.0.1')
