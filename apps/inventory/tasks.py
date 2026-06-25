"""
Celery tasks for inventory monitoring — low stock alerts and expiry checks.
"""

import logging

from celery import shared_task

from django.utils import timezone

logger = logging.getLogger("welspring")


@shared_task
def check_low_stock_alerts():
    """
    Check for items below minimum stock level and log alerts.
    Designed to run daily via Celery Beat.
    """
    from django.db.models import F

    from apps.inventory.models import InventoryItem

    low_stock_items = InventoryItem.objects.filter(
        is_active=True,
        current_stock__lte=F("minimum_stock_level"),
    )

    if low_stock_items.exists():
        for item in low_stock_items:
            logger.warning(
                f"LOW STOCK ALERT: {item.item_name} ({item.item_code}) — "
                f"Current: {item.current_stock}, Minimum: {item.minimum_stock_level}"
            )

        logger.info(
            f"Low stock alert: {low_stock_items.count()} items below minimum level"
        )
    else:
        logger.info("Stock check complete — all items above minimum levels")

    return low_stock_items.count()


@shared_task
def check_expiring_batches(days_threshold: int = 30):
    """
    Check for batches expiring within the threshold and log alerts.
    Designed to run daily via Celery Beat.
    """
    from apps.inventory.models import InventoryBatch

    threshold_date = timezone.now().date() + timezone.timedelta(days=days_threshold)

    expiring_batches = InventoryBatch.objects.filter(
        status="active",
        expiry_date__lte=threshold_date,
    ).select_related("item")

    if expiring_batches.exists():
        for batch in expiring_batches:
            days_left = (batch.expiry_date - timezone.now().date()).days
            logger.warning(
                f"EXPIRY ALERT: {batch.item.item_name} — Batch {batch.batch_number} "
                f"expires in {days_left} days ({batch.expiry_date}), "
                f"remaining quantity: {batch.quantity}"
            )

        logger.info(
            f"Expiry check: {expiring_batches.count()} batches expiring within {days_threshold} days"
        )
    else:
        logger.info(
            f"Expiry check complete — no batches expiring within {days_threshold} days"
        )

    return expiring_batches.count()
