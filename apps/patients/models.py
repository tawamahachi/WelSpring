import uuid

from encrypted_model_fields.fields import EncryptedCharField

from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User


def patient_document_path(instance, filename):
    """Generate upload path for patient documents"""
    return f"patients/{instance.patient.patient_id}/documents/{filename}"


class Patient(models.Model):
    """
    Core Patient model storing demographic and medical information
    """

    GENDER_CHOICES = [
        ("M", "Male"),
        ("F", "Female"),
        ("O", "Other"),
    ]

    BLOOD_TYPE_CHOICES = [
        ("A+", "A Positive"),
        ("A-", "A Negative"),
        ("B+", "B Positive"),
        ("B-", "B Negative"),
        ("AB+", "AB Positive"),
        ("AB-", "AB Negative"),
        ("O+", "O Positive"),
        ("O-", "O Negative"),
        ("Unknown", "Unknown"),
    ]

    STATUS_CHOICES = [
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("deceased", "Deceased"),
    ]

    # Primary Key
    patient_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient_number = models.CharField(max_length=20, unique=True, editable=False)

    # Personal Information
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)

    # Identification
    national_id = EncryptedCharField(
        max_length=20,
        blank=True,
        validators=[
            RegexValidator(
                regex=r"^\d{2}-\d{6,7}[A-Z]\d{2}$",
                message="Invalid Zimbabwe National ID format (e.g., 63-123456A23)",
            )
        ],
    )
    passport_number = models.CharField(max_length=20, blank=True)

    # Contact Information
    phone_primary = models.CharField(max_length=20)
    phone_secondary = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    physical_address = models.TextField()
    city = models.CharField(max_length=100, default="Harare")

    # Emergency Contact
    emergency_contact_name = models.CharField(max_length=200)
    emergency_contact_phone = models.CharField(max_length=20)
    emergency_contact_relationship = models.CharField(max_length=100, blank=True)

    # Medical Information
    blood_type = models.CharField(
        max_length=10, choices=BLOOD_TYPE_CHOICES, default="Unknown"
    )
    allergies = models.TextField(
        blank=True,
        help_text="List all known allergies (medications, food, environmental)",
    )
    chronic_conditions = models.JSONField(
        default=list,
        blank=True,
        help_text="List of chronic conditions: hypertension, diabetes, etc.",
    )
    is_chronic_patient = models.BooleanField(default=False, db_index=True)

    # Medical Aid Information
    medical_aid_provider = models.CharField(max_length=100, blank=True)
    medical_aid_number = models.CharField(max_length=50, blank=True)
    medical_aid_principal_member = models.CharField(max_length=200, blank=True)

    # Status and Metadata
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="active", db_index=True
    )
    general_notes = models.TextField(
        blank=True, help_text="General notes about the patient"
    )

    # Timestamps and tracking
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="patients_created"
    )

    class Meta:
        db_table = "patients"
        verbose_name = _("patient")
        verbose_name_plural = _("patients")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["patient_number"]),
            models.Index(fields=["first_name", "last_name"]),
            models.Index(fields=["phone_primary"]),
            # NOTE: no index on `national_id` — it is an EncryptedCharField, so the
            # stored value is non-deterministic ciphertext. An index (or equality/
            # contains lookup) on it cannot work. Add a separate searchable blind-index
            # (HMAC) column if national-ID lookup is needed later.
            models.Index(fields=["is_chronic_patient"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"{self.get_full_name()} ({self.patient_number})"

    def save(self, *args, **kwargs):
        # Auto-generate patient number if not set
        if not self.patient_number:
            self.patient_number = self._generate_patient_number()
        super().save(*args, **kwargs)

    def _generate_patient_number(self):
        """Generate unique patient number: WS-YYYYMMDD-XXXX"""
        from django.db.models import Max

        today = timezone.now().date()
        prefix = f"WS-{today.strftime('%Y%m%d')}"

        # Get last patient number for today
        last_patient = Patient.objects.filter(
            patient_number__startswith=prefix
        ).aggregate(Max("patient_number"))

        if last_patient["patient_number__max"]:
            last_number = int(last_patient["patient_number__max"].split("-")[-1])
            new_number = last_number + 1
        else:
            new_number = 1

        return f"{prefix}-{new_number:04d}"

    def get_full_name(self):
        """Return patient's full name"""
        if self.middle_name:
            return f"{self.first_name} {self.middle_name} {self.last_name}"
        return f"{self.first_name} {self.last_name}"

    def get_age(self):
        """Calculate patient's current age"""
        today = timezone.now().date()
        age = today.year - self.date_of_birth.year
        if today.month < self.date_of_birth.month or (
            today.month == self.date_of_birth.month
            and today.day < self.date_of_birth.day
        ):
            age -= 1
        return age

    def get_chronic_conditions_display(self):
        """Return formatted list of chronic conditions"""
        if not self.chronic_conditions:
            return "None"
        return ", ".join(self.chronic_conditions)

    def has_medical_aid(self):
        """Check if patient has medical aid coverage"""
        return bool(self.medical_aid_provider and self.medical_aid_number)


class PatientDocument(models.Model):
    """
    Store patient-related documents (test results, scans, certificates, etc.)
    """

    DOCUMENT_TYPE_CHOICES = [
        ("test_result", "Lab/Test Result"),
        ("ultrasound", "Ultrasound Image"),
        ("xray", "X-Ray"),
        ("certificate", "Medical Certificate"),
        ("referral", "Referral Letter"),
        ("other", "Other"),
    ]

    document_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="documents"
    )
    document_type = models.CharField(max_length=20, choices=DOCUMENT_TYPE_CHOICES)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to=patient_document_path)
    file_size = models.IntegerField(help_text="File size in bytes")
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "patient_documents"
        verbose_name = _("patient document")
        verbose_name_plural = _("patient documents")
        ordering = ["-uploaded_at"]
        indexes = [
            models.Index(fields=["patient", "uploaded_at"]),
            models.Index(fields=["document_type"]),
        ]

    def __str__(self):
        return f"{self.title} - {self.patient.get_full_name()}"

    def save(self, *args, **kwargs):
        if self.file:
            self.file_size = self.file.size
        super().save(*args, **kwargs)


class PatientNote(models.Model):
    """
    General notes about patients (not visit-specific)
    """

    note_id = models.BigAutoField(primary_key=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="notes")
    note = models.TextField()
    is_alert = models.BooleanField(
        default=False, help_text="Mark as alert to show prominently in patient profile"
    )
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "patient_notes"
        verbose_name = _("patient note")
        verbose_name_plural = _("patient notes")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["patient", "is_alert"]),
        ]

    def __str__(self):
        return f"Note for {self.patient.get_full_name()} - {self.created_at.date()}"


class PatientConsent(models.Model):
    """
    Track patient consent for data processing and notifications
    """

    CONSENT_TYPE_CHOICES = [
        ("data_processing", "Data Processing (Medical Records)"),
        ("sms_notifications", "SMS Notifications"),
        ("data_sharing", "Data Sharing with external providers"),
    ]

    consent_id = models.BigAutoField(primary_key=True)
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="consents"
    )
    consent_type = models.CharField(max_length=50, choices=CONSENT_TYPE_CHOICES)
    granted = models.BooleanField(default=False)
    granted_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        db_table = "patient_consents"
        verbose_name = _("patient consent")
        verbose_name_plural = _("patient consents")
        unique_together = ["patient", "consent_type"]

    def __str__(self):
        return f"{self.get_consent_type_display()} - {self.patient.get_full_name()}: {'Granted' if self.granted else 'Denied'}"
