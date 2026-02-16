from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from apps.patients.models import Patient
from apps.accounts.models import User
import uuid


class SMSLog(models.Model):
    """
    Track all SMS messages sent through the system
    """

    MESSAGE_TYPE_CHOICES = [
        ('appointment_confirmation', 'Appointment Confirmation'),
        ('appointment_reminder', 'Appointment Reminder'),
        ('payment_receipt', 'Payment Receipt'),
        ('queue_notification', 'Queue Position Notification'),
        ('general', 'General Message'),
        ('chronic_review_reminder', 'Chronic Review Reminder'),
        ('test_results_ready', 'Test Results Ready'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('delivered', 'Delivered'),
        ('failed', 'Failed'),
    ]

    sms_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient_phone = models.CharField(max_length=20)
    patient = models.ForeignKey(
        Patient,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sms_messages'
    )
    message_type = models.CharField(max_length=30, choices=MESSAGE_TYPE_CHOICES)
    message_content = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    # Provider details (Africa's Talking)
    cost = models.DecimalField(max_digits=6, decimal_places=4, null=True, blank=True)
    provider_message_id = models.CharField(max_length=255, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    # Error tracking
    error_message = models.TextField(blank=True)
    retry_count = models.IntegerField(default=0)

    # Sender
    sent_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sms_sent'
    )

    class Meta:
        db_table = 'sms_logs'
        verbose_name = _('SMS log')
        verbose_name_plural = _('SMS logs')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient_phone', 'created_at']),
            models.Index(fields=['patient', 'created_at']),
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['message_type']),
        ]

    def __str__(self):
        return f"SMS to {self.recipient_phone} - {self.message_type}"

    def mark_as_sent(self, provider_message_id=''):
        """Mark SMS as sent"""
        self.status = 'sent'
        self.sent_at = timezone.now()
        self.provider_message_id = provider_message_id
        self.save(update_fields=['status', 'sent_at', 'provider_message_id'])

    def mark_as_delivered(self):
        """Mark SMS as delivered"""
        self.status = 'delivered'
        self.delivered_at = timezone.now()
        self.save(update_fields=['status', 'delivered_at'])

    def mark_as_failed(self, error_message=''):
        """Mark SMS as failed"""
        self.status = 'failed'
        self.error_message = error_message
        self.retry_count += 1
        self.save(update_fields=['status', 'error_message', 'retry_count'])


class SMSTemplate(models.Model):
    """
    Reusable SMS message templates
    """

    template_id = models.BigAutoField(primary_key=True)
    template_name = models.CharField(max_length=100, unique=True)
    message_type = models.CharField(max_length=30, choices=SMSLog.MESSAGE_TYPE_CHOICES)
    template_content = models.TextField(
        help_text='Use {patient_name}, {date}, {time}, {amount}, etc. as placeholders'
    )
    is_active = models.BooleanField(default=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'sms_templates'
        verbose_name = _('SMS template')
        verbose_name_plural = _('SMS templates')
        ordering = ['template_name']

    def __str__(self):
        return self.template_name


class EmailLog(models.Model):
    """
    Track emails sent through the system
    """

    EMAIL_TYPE_CHOICES = [
        ('appointment_confirmation', 'Appointment Confirmation'),
        ('payment_receipt', 'Payment Receipt'),
        ('medical_report', 'Medical Report'),
        ('test_results', 'Test Results'),
        ('monthly_statement', 'Monthly Statement'),
        ('general', 'General Email'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('failed', 'Failed'),
    ]

    email_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient_email = models.EmailField()
    patient = models.ForeignKey(
        Patient,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='emails'
    )
    email_type = models.CharField(max_length=30, choices=EMAIL_TYPE_CHOICES)
    subject = models.CharField(max_length=255)
    body = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    # Attachments
    has_attachments = models.BooleanField(default=False)
    attachment_paths = models.JSONField(default=list, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    # Error tracking
    error_message = models.TextField(blank=True)

    # Sender
    sent_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    class Meta:
        db_table = 'email_logs'
        verbose_name = _('email log')
        verbose_name_plural = _('email logs')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient_email', 'created_at']),
            models.Index(fields=['patient', 'created_at']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"Email to {self.recipient_email} - {self.subject}"
