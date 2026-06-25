"""
Shared utility functions for Wellspring Clinic Management System.
"""

from typing import Optional


def serve_protected_file(file_field, download_name: Optional[str] = None):
    """
    Stream a FieldFile to the client behind the view's authentication/permission
    checks, as an attachment. Use this for PHI files (patient documents, lab
    results) instead of exposing MEDIA_ROOT URLs directly.

    Returns a FileResponse, or raises Http404 if no file is attached or it is
    missing from storage.
    """
    from django.http import FileResponse, Http404

    if not file_field:
        raise Http404("No file attached to this record.")
    try:
        handle = file_field.open("rb")
    except (FileNotFoundError, ValueError):
        raise Http404("File not found in storage.")
    name = download_name or file_field.name.rsplit("/", 1)[-1]
    return FileResponse(handle, as_attachment=True, filename=name)


def get_client_ip(request) -> str:
    """
    Extract the client IP address from the request.

    By default only REMOTE_ADDR is trusted, which is correct when gunicorn is
    exposed directly (as in docker-compose). X-Forwarded-For is client-supplied
    and therefore spoofable, so it is only honoured when USE_X_FORWARDED_FOR is
    enabled — set that True ONLY when running behind a trusted reverse proxy
    (nginx / load balancer) that overwrites the header. This prevents spoofing of
    rate-limit buckets and audit-log IP addresses.
    """
    from django.conf import settings

    if getattr(settings, "USE_X_FORWARDED_FOR", False):
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if x_forwarded_for:
            return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "127.0.0.1")
