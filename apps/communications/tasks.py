"""
Celery tasks for communications — SMS sending with retry logic.
"""

import logging

from celery import shared_task

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger("welspring")


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_sms_task(self, sms_log_id: str):
    """
    Send an SMS message via Africa's Talking.

    Implements exponential backoff retry (1min, 2min, 4min).
    Updates SMSLog record with delivery status.
    """
    from apps.communications.models import SMSLog

    try:
        sms = SMSLog.objects.get(sms_id=sms_log_id)
    except SMSLog.DoesNotExist:
        logger.error(f"SMSLog {sms_log_id} not found")
        return

    if not getattr(settings, "SMS_ENABLED", False):
        logger.info(f"SMS disabled — skipping send to {sms.recipient_phone}")
        return

    try:
        import africastalking

        africastalking.initialize(
            username=settings.AT_USERNAME,
            api_key=settings.AT_API_KEY,
        )
        sms_service = africastalking.SMS

        response = sms_service.send(
            message=sms.message_content,
            recipients=[sms.recipient_phone],
            sender_id=getattr(settings, "AT_SENDER_ID", None),
        )

        # Parse response
        recipients = response.get("SMSMessageData", {}).get("Recipients", [])
        if recipients:
            recipient = recipients[0]
            provider_id = recipient.get("messageId", "")
            cost = recipient.get("cost", "0")
            sms.mark_as_sent(provider_message_id=provider_id)
            logger.info(
                f"SMS sent to {sms.recipient_phone} — ID: {provider_id}, cost: {cost}"
            )
        else:
            raise Exception("No recipients in response")

    except Exception as exc:
        sms.mark_as_failed(error_message=str(exc))
        logger.error(f"SMS send failed to {sms.recipient_phone}: {exc}")
        # Retry with exponential backoff
        raise self.retry(exc=exc, countdown=60 * (2**self.request.retries))


@shared_task
def send_appointment_reminders():
    """
    Send SMS reminders for appointments scheduled tomorrow.
    Designed to run daily via Celery Beat (e.g., at 6 PM).
    """
    from apps.appointments.models import Appointment
    from apps.communications.models import SMSLog, SMSTemplate

    tomorrow = timezone.now().date() + timezone.timedelta(days=1)
    appointments = Appointment.objects.filter(
        appointment_date=tomorrow,
        status="scheduled",
    ).select_related("patient")

    template = SMSTemplate.objects.filter(
        message_type="appointment_reminder",
        is_active=True,
    ).first()

    if not template:
        logger.warning("No active appointment_reminder SMS template found")
        return

    sent_count = 0
    for appt in appointments:
        if not appt.patient.phone_primary:
            continue

        message = template.template_content.format(
            patient_name=appt.patient.get_full_name(),
            date=appt.appointment_date.strftime("%d %B %Y"),
            time=appt.appointment_time.strftime("%H:%M"),
        )

        sms = SMSLog.objects.create(
            recipient_phone=appt.patient.phone_primary,
            patient=appt.patient,
            message_type="appointment_reminder",
            message_content=message,
        )
        send_sms_task.delay(str(sms.sms_id))
        sent_count += 1

    logger.info(f"Queued {sent_count} appointment reminders for {tomorrow}")


@shared_task
def send_chronic_review_reminders():
    """
    Send SMS reminders for overdue chronic care reviews.
    Designed to run weekly via Celery Beat.
    """
    from apps.communications.models import SMSLog, SMSTemplate
    from apps.emr.models import ChronicMonitoring

    overdue = (
        ChronicMonitoring.objects.filter(
            next_review_date__lte=timezone.now().date(),
        )
        .select_related("patient")
        .distinct("patient")
    )

    template = SMSTemplate.objects.filter(
        message_type="chronic_review_reminder",
        is_active=True,
    ).first()

    if not template:
        logger.warning("No active chronic_review_reminder SMS template found")
        return

    sent_count = 0
    for record in overdue:
        if not record.patient.phone_primary:
            continue

        message = template.template_content.format(
            patient_name=record.patient.get_full_name(),
        )

        sms = SMSLog.objects.create(
            recipient_phone=record.patient.phone_primary,
            patient=record.patient,
            message_type="chronic_review_reminder",
            message_content=message,
        )
        send_sms_task.delay(str(sms.sms_id))
        sent_count += 1

    logger.info(f"Queued {sent_count} chronic review reminders")
