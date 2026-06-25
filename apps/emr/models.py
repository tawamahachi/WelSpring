import uuid

from encrypted_model_fields.fields import EncryptedTextField

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.patients.models import Patient


class Visit(models.Model):
    """
    Core medical visit/consultation record
    """

    VISIT_TYPE_CHOICES = [
        ("consultation", "GP Consultation"),
        ("chronic_care", "Chronic Care Review"),
        ("medical_exam", "Medical Examination"),
        ("ultrasound", "Ultrasound Scan"),
        ("wound_care", "Wound Care/Dressing"),
        ("family_planning", "Family Planning"),
    ]

    STATUS_CHOICES = [
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
    ]

    visit_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="visits"
    )
    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="visits",
    )
    visit_date = models.DateField(db_index=True)
    visit_time = models.TimeField()
    visit_type = models.CharField(max_length=20, choices=VISIT_TYPE_CHOICES)
    practitioner = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="visits_conducted"
    )

    # SOAP Notes
    chief_complaint = EncryptedTextField(
        help_text="Subjective: Why is the patient here?"
    )
    history_present_illness = EncryptedTextField(blank=True)

    # Vital Signs (stored as JSON for flexibility)
    vital_signs = models.JSONField(
        default=dict,
        blank=True,
        help_text="BP, temperature, pulse, respiratory rate, weight, height, BMI, glucose, SpO2",
    )

    # Objective findings
    physical_examination = EncryptedTextField(blank=True)

    # Assessment
    diagnosis = EncryptedTextField(help_text="Primary and secondary diagnoses")

    # Plan
    assessment_plan = EncryptedTextField(
        blank=True, help_text="Treatment plan and recommendations"
    )
    follow_up_date = models.DateField(null=True, blank=True)
    follow_up_instructions = models.TextField(blank=True)

    # General notes
    visit_notes = EncryptedTextField(blank=True)

    # Status
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="in_progress"
    )

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "visits"
        verbose_name = _("visit")
        verbose_name_plural = _("visits")
        ordering = ["-visit_date", "-visit_time"]
        indexes = [
            models.Index(fields=["patient", "visit_date"]),
            models.Index(fields=["practitioner", "visit_date"]),
            models.Index(fields=["visit_type", "visit_date"]),
        ]

    def __str__(self):
        return f"{self.patient.get_full_name()} - {self.visit_date}"

    def get_bmi(self):
        """Calculate BMI from vital signs"""
        if self.vital_signs.get("weight") and self.vital_signs.get("height"):
            weight = float(self.vital_signs["weight"])
            height = float(self.vital_signs["height"]) / 100  # Convert cm to m
            return round(weight / (height**2), 1)
        return None

    def save(self, *args, **kwargs):
        # Auto-calculate BMI
        if self.vital_signs.get("weight") and self.vital_signs.get("height"):
            self.vital_signs["bmi"] = self.get_bmi()
        super().save(*args, **kwargs)


class Prescription(models.Model):
    """
    Prescription header/master record
    """

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("dispensed", "Dispensed"),
        ("partially_dispensed", "Partially Dispensed"),
        ("cancelled", "Cancelled"),
    ]

    prescription_id = models.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False
    )
    visit = models.ForeignKey(
        Visit, on_delete=models.CASCADE, related_name="prescriptions"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="prescriptions"
    )
    prescribed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="prescriptions_written"
    )
    prescription_date = models.DateField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    # Dispensing info
    dispensed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="prescriptions_dispensed",
    )
    dispensed_at = models.DateTimeField(null=True, blank=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "prescriptions"
        verbose_name = _("prescription")
        verbose_name_plural = _("prescriptions")
        ordering = ["-prescription_date"]
        indexes = [
            models.Index(fields=["patient", "prescription_date"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"Prescription for {self.patient.get_full_name()} - {self.prescription_date}"


class PrescriptionItem(models.Model):
    """
    Individual medication items in a prescription
    """

    item_id = models.BigAutoField(primary_key=True)
    prescription = models.ForeignKey(
        Prescription, on_delete=models.CASCADE, related_name="items"
    )
    medication_name = models.CharField(max_length=200)
    dosage = models.CharField(max_length=100, help_text="e.g., 500mg, 10ml")
    frequency = models.CharField(
        max_length=100, help_text="e.g., twice daily, three times daily"
    )
    duration = models.CharField(max_length=100, help_text="e.g., 7 days, 2 weeks")
    quantity_prescribed = models.IntegerField(help_text="Total quantity to dispense")
    quantity_dispensed = models.IntegerField(default=0)
    instructions = models.TextField(help_text="Patient instructions")

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "prescription_items"
        verbose_name = _("prescription item")
        verbose_name_plural = _("prescription items")

    def __str__(self):
        return f"{self.medication_name} - {self.dosage}"

    def is_fully_dispensed(self):
        return self.quantity_dispensed >= self.quantity_prescribed


class ChronicMonitoring(models.Model):
    """
    Specialized records for chronic disease monitoring (BP, Diabetes)
    """

    CONDITION_CHOICES = [
        ("hypertension", "Hypertension"),
        ("diabetes", "Diabetes"),
        ("both", "Hypertension & Diabetes"),
    ]

    ADHERENCE_CHOICES = [
        ("excellent", "Excellent"),
        ("good", "Good"),
        ("fair", "Fair"),
        ("poor", "Poor"),
    ]

    CONTROL_STATUS_CHOICES = [
        ("controlled", "Well Controlled"),
        ("fair_control", "Fair Control"),
        ("poor_control", "Poor Control"),
    ]

    monitoring_id = models.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="chronic_monitoring"
    )
    visit = models.ForeignKey(
        Visit, on_delete=models.CASCADE, related_name="chronic_monitoring"
    )
    monitoring_date = models.DateField(auto_now_add=True)
    condition_type = models.CharField(max_length=20, choices=CONDITION_CHOICES)

    # Vitals
    bp_systolic = models.IntegerField(
        null=True, blank=True, help_text="Systolic BP (mmHg)"
    )
    bp_diastolic = models.IntegerField(
        null=True, blank=True, help_text="Diastolic BP (mmHg)"
    )
    glucose_fasting = models.DecimalField(
        max_digits=5,
        decimal_places=1,
        null=True,
        blank=True,
        help_text="Fasting glucose (mmol/L)",
    )
    glucose_random = models.DecimalField(
        max_digits=5,
        decimal_places=1,
        null=True,
        blank=True,
        help_text="Random glucose (mmol/L)",
    )
    weight = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True, help_text="Weight (kg)"
    )
    bmi = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)

    # Medication
    current_medications = models.JSONField(
        default=list, help_text="List of current medications"
    )
    medication_adherence = models.CharField(
        max_length=20, choices=ADHERENCE_CHOICES, blank=True
    )
    side_effects = models.TextField(blank=True)

    # Lifestyle
    lifestyle_diet = models.TextField(blank=True)
    lifestyle_exercise = models.TextField(blank=True)
    lifestyle_smoking = models.BooleanField(default=False)
    lifestyle_alcohol = models.BooleanField(default=False)

    # Assessment
    complications_noted = models.TextField(blank=True)
    patient_education_provided = models.TextField(blank=True)
    next_review_date = models.DateField(null=True, blank=True)
    control_status = models.CharField(
        max_length=20, choices=CONTROL_STATUS_CHOICES, blank=True
    )

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "chronic_monitoring"
        verbose_name = _("chronic monitoring record")
        verbose_name_plural = _("chronic monitoring records")
        ordering = ["-monitoring_date"]
        indexes = [
            models.Index(fields=["patient", "monitoring_date"]),
            models.Index(fields=["condition_type", "monitoring_date"]),
        ]

    def __str__(self):
        return f"{self.patient.get_full_name()} - {self.condition_type} - {self.monitoring_date}"


class LabTest(models.Model):
    """
    Laboratory test orders and results
    """

    STATUS_CHOICES = [
        ("ordered", "Ordered"),
        ("sample_collected", "Sample Collected"),
        ("sent_to_lab", "Sent to Lab"),
        ("results_received", "Results Received"),
        ("cancelled", "Cancelled"),
    ]

    TEST_TYPE_CHOICES = [
        ("blood_count", "Full Blood Count"),
        ("lipid_profile", "Lipid Profile"),
        ("renal_function", "Renal Function Tests"),
        ("liver_function", "Liver Function Tests"),
        ("hba1c", "HbA1c (Diabetes)"),
        ("urinalysis", "Urinalysis"),
        ("pregnancy_test", "Pregnancy Test"),
        ("malaria_test", "Malaria Test"),
        ("hiv_test", "HIV Test"),
        ("other", "Other"),
    ]

    test_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visit = models.ForeignKey(Visit, on_delete=models.CASCADE, related_name="lab_tests")
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="lab_tests"
    )
    ordered_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    test_date = models.DateField(auto_now_add=True)
    test_type = models.CharField(max_length=30, choices=TEST_TYPE_CHOICES)
    test_details = models.TextField(blank=True, help_text="Specific tests requested")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="ordered")

    # Results
    results = EncryptedTextField(blank=True)
    results_file = models.FileField(upload_to="lab_results/", blank=True)
    abnormal_flags = models.TextField(blank=True, help_text="Any abnormal results")
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lab_tests_reviewed",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "lab_tests"
        verbose_name = _("lab test")
        verbose_name_plural = _("lab tests")
        ordering = ["-test_date"]
        indexes = [
            models.Index(fields=["patient", "test_date"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"{self.test_type} - {self.patient.get_full_name()} - {self.test_date}"


class Referral(models.Model):
    """
    Referrals to specialists or other facilities
    """

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("sent", "Sent"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    referral_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visit = models.ForeignKey(Visit, on_delete=models.CASCADE, related_name="referrals")
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="referrals"
    )
    referred_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    referral_date = models.DateField(auto_now_add=True)

    # Referral details
    specialist_type = models.CharField(
        max_length=100, help_text="e.g., Cardiologist, Orthopedic"
    )
    facility_name = models.CharField(max_length=200, blank=True)
    reason_for_referral = models.TextField()
    clinical_summary = EncryptedTextField(
        help_text="Brief clinical history and findings"
    )
    investigation_results = EncryptedTextField(blank=True)

    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    referral_letter_generated = models.BooleanField(default=False)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "referrals"
        verbose_name = _("referral")
        verbose_name_plural = _("referrals")
        ordering = ["-referral_date"]
        indexes = [
            models.Index(fields=["patient", "referral_date"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"Referral to {self.specialist_type} for {self.patient.get_full_name()}"
