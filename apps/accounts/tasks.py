"""
Celery tasks for the accounts/ops domain — scheduled database backups.
"""

import logging

from celery import shared_task

from django.core.management import call_command

logger = logging.getLogger("welspring")


@shared_task
def backup_database_task():
    """
    Run the database backup management command.
    Designed to run daily via Celery Beat (see CELERY_BEAT_SCHEDULE).
    """
    try:
        call_command("backup_database")
        logger.info("Scheduled database backup completed successfully.")
        return True
    except Exception:
        logger.exception("Scheduled database backup FAILED")
        raise
