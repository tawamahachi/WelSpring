import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User
from apps.patients.models import Patient


class Appointment(models.Model):
    """
    Patient appointment scheduling
    """

    SERVICE_TYPE_CHOICES = [
        ("consultation", "GP Consultation"),
        ("chronic_care", "Chronic Care Review"),
        ("medical_exam", "Medical Examination"),
        ("ultrasound", "Ultrasound Scan"),
        ("wound_care", "Wound Care/Dressing"),
        ("family_planning", "Family Planning"),
    ]

    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("confirmed", "Confirmed"),
        ("checked_in", "Checked In"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("no_show", "No Show"),
        ("cancelled", "Cancelled"),
        ("rescheduled", "Rescheduled"),
    ]

    appointment_id = models.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="appointments"
    )
    appointment_date = models.DateField(db_index=True)
    appointment_time = models.TimeField()
    service_type = models.CharField(
        max_length=20, choices=SERVICE_TYPE_CHOICES, db_index=True
    )
    service_subtype = models.CharField(
        max_length=50,
        blank=True,
        help_text="e.g., driver_medical, pre_employment, study_permit",
    )
    practitioner = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="appointments",
        limit_choices_to={"role__in": ["doctor", "nurse"]},
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="scheduled", db_index=True
    )
    is_walk_in = models.BooleanField(default=False)

    # Additional information
    notes = models.TextField(blank=True)
    special_requirements = models.TextField(blank=True)

    # Timestamps
    checked_in_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    # SMS tracking
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    confirmation_sent_at = models.DateTimeField(null=True, blank=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="appointments_created"
    )

    class Meta:
        db_table = "appointments"
        verbose_name = _("appointment")
        verbose_name_plural = _("appointments")
        ordering = ["appointment_date", "appointment_time"]
        indexes = [
            models.Index(fields=["appointment_date", "appointment_time"]),
            models.Index(fields=["patient", "appointment_date"]),
            models.Index(fields=["practitioner", "appointment_date"]),
            models.Index(fields=["status", "appointment_date"]),
        ]

    def __str__(self):
        return f"{self.patient.get_full_name()} - {self.appointment_date} {self.appointment_time}"

    def clean(self):
        """Validate appointment doesn't conflict with existing appointments"""
        if self.practitioner and self.appointment_date and self.appointment_time:
            # Check for overlapping appointments (within 30 minutes)
            from datetime import timedelta

            start_time = (
                timezone.datetime.combine(self.appointment_date, self.appointment_time)
                - timedelta(minutes=30)
            ).time()
            end_time = (
                timezone.datetime.combine(self.appointment_date, self.appointment_time)
                + timedelta(minutes=30)
            ).time()

            overlapping = Appointment.objects.filter(
                practitioner=self.practitioner,
                appointment_date=self.appointment_date,
                appointment_time__range=(start_time, end_time),
                status__in=["scheduled", "confirmed", "checked_in"],
            ).exclude(appointment_id=self.appointment_id)

            if overlapping.exists():
                raise ValidationError(
                    f"Practitioner {self.practitioner} already has an appointment at this time"
                )

    def check_in(self):
        """Check in patient for appointment"""
        self.status = "checked_in"
        self.checked_in_at = timezone.now()
        self.save(update_fields=["status", "checked_in_at"])

        # Create queue entry
        Queue.objects.create(
            appointment=self, patient=self.patient, service_type=self.service_type
        )

    def mark_no_show(self):
        """Mark appointment as no-show"""
        self.status = "no_show"
        self.save(update_fields=["status"])

    def cancel(self, reason=""):
        """Cancel appointment"""
        self.status = "cancelled"
        self.cancellation_reason = reason
        self.cancelled_at = timezone.now()
        self.save(update_fields=["status", "cancellation_reason", "cancelled_at"])

    def complete(self):
        """Mark appointment as completed"""
        self.status = "completed"
        self.completed_at = timezone.now()
        self.save(update_fields=["status", "completed_at"])


class Queue(models.Model):
    """
    Patient queue management for walk-ins and checked-in appointments
    """

    STATUS_CHOICES = [
        ("waiting", "Waiting"),
        ("called", "Called"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    PRIORITY_CHOICES = [
        ("normal", "Normal"),
        ("urgent", "Urgent"),
    ]

    queue_id = models.BigAutoField(primary_key=True)
    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="queue_entries",
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="queue_entries"
    )
    queue_number = models.IntegerField(editable=False)  # Auto-generated daily
    service_type = models.CharField(
        max_length=20, choices=Appointment.SERVICE_TYPE_CHOICES
    )
    priority = models.CharField(
        max_length=10, choices=PRIORITY_CHOICES, default="normal"
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="waiting", db_index=True
    )

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    called_at = models.DateTimeField(null=True, blank=True)
    in_progress_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    # Estimated wait time (minutes)
    estimated_wait_minutes = models.IntegerField(null=True, blank=True)

    class Meta:
        db_table = "queue"
        verbose_name = _("queue entry")
        verbose_name_plural = _("queue entries")
        ordering = ["priority", "created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["queue_number", "created_at"]),
        ]

    def __str__(self):
        return f"Queue #{self.queue_number} - {self.patient.get_full_name()}"

    def save(self, *args, **kwargs):
        # Auto-generate queue number for today
        if not self.queue_number:
            self.queue_number = self._generate_queue_number()
        super().save(*args, **kwargs)

    def _generate_queue_number(self):
        """Generate daily queue number"""
        from django.db.models import Max

        today = timezone.now().date()
        today_start = timezone.make_aware(
            timezone.datetime.combine(today, timezone.datetime.min.time())
        )
        today_end = timezone.make_aware(
            timezone.datetime.combine(today, timezone.datetime.max.time())
        )

        last_queue = Queue.objects.filter(
            created_at__range=(today_start, today_end)
        ).aggregate(Max("queue_number"))

        if last_queue["queue_number__max"]:
            return last_queue["queue_number__max"] + 1
        return 1

    def call_patient(self):
        """Call patient from queue"""
        self.status = "called"
        self.called_at = timezone.now()
        self.save(update_fields=["status", "called_at"])

    def start_service(self):
        """Mark service as in progress"""
        self.status = "in_progress"
        self.in_progress_at = timezone.now()
        self.save(update_fields=["status", "in_progress_at"])

    def complete_service(self):
        """Mark service as completed"""
        self.status = "completed"
        self.completed_at = timezone.now()
        self.save(update_fields=["status", "completed_at"])

        # Update appointment if exists
        if self.appointment:
            self.appointment.complete()

    def calculate_wait_time(self):
        """Calculate estimated wait time based on queue position"""
        # Count patients ahead in queue
        patients_ahead = Queue.objects.filter(
            status__in=["waiting", "called"], created_at__lt=self.created_at
        ).count()

        # Assume 15 minutes per patient (average)
        self.estimated_wait_minutes = patients_ahead * 15
        self.save(update_fields=["estimated_wait_minutes"])
        return self.estimated_wait_minutes


class AppointmentReminder(models.Model):
    """
    Track SMS reminders sent for appointments
    """

    REMINDER_TYPE_CHOICES = [
        ("confirmation", "Appointment Confirmation"),
        ("day_before", "Day Before Reminder"),
        ("morning_of", "Morning Of Reminder"),
        ("rescheduled", "Rescheduled Notification"),
    ]

    reminder_id = models.BigAutoField(primary_key=True)
    appointment = models.ForeignKey(
        Appointment, on_delete=models.CASCADE, related_name="reminders"
    )
    reminder_type = models.CharField(max_length=20, choices=REMINDER_TYPE_CHOICES)
    sent_at = models.DateTimeField(auto_now_add=True)
    sms_message_id = models.CharField(max_length=255, blank=True)  # From SMS provider
    delivery_status = models.CharField(
        max_length=50, blank=True
    )  # success, failed, pending
    error_message = models.TextField(blank=True)

    class Meta:
        db_table = "appointment_reminders"
        verbose_name = _("appointment reminder")
        verbose_name_plural = _("appointment reminders")
        ordering = ["-sent_at"]

    def __str__(self):
        return f"{self.reminder_type} for {self.appointment}"
