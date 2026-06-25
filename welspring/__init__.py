"""
Wellspring Clinic Management System
"""

# Import celery app for auto-loading when Django starts
from .celery import app as celery_app

__all__ = ("celery_app",)
