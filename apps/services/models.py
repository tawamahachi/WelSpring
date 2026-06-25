import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User
from apps.emr.models import Visit
from apps.patients.models import Patient


def ultrasound_image_path(instance, filename):
    """Generate upload path for ultrasound images"""
    return f"ultrasound/{instance.patient.patient_id}/{filename}"


def wound_photo_path(instance, filename):
    """Generate upload path for wound care photos"""
    return f"wound_care/{instance.patient.patient_id}/{filename}"


class MedicalExamination(models.Model):
    """
    Medical examination records (pre-employment, driver's license, study permits, etc.)
    """

    EXAM_TYPE_CHOICES = [
        ("pre_employment", "Pre-Employment Medical"),
        ("driver_license", "Driver's License Medical"),
        ("study_permit", "Study Permit Medical"),
        ("fitness_certificate", "General Fitness Certificate"),
    ]

    exam_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visit = models.ForeignKey(
        Visit, on_delete=models.CASCADE, related_name="medical_exams"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="medical_exams"
    )
    exam_type = models.CharField(max_length=30, choices=EXAM_TYPE_CHOICES)
    requesting_organization = models.CharField(
        max_length=255, blank=True, help_text="Employer, institution, etc."
    )
    exam_date = models.DateField(auto_now_add=True)
    examiner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    # Examination findings
    general_appearance = models.TextField(blank=True)
    cardiovascular = models.TextField(blank=True)
    respiratory = models.TextField(blank=True)
    abdominal = models.TextField(blank=True)
    neurological = models.TextField(blank=True)
    musculoskeletal = models.TextField(blank=True)

    # Specific measurements
    vision_right = models.CharField(
        max_length=20, blank=True, help_text="e.g., 6/6, 6/9"
    )
    vision_left = models.CharField(max_length=20, blank=True)
    hearing_right = models.CharField(max_length=50, blank=True)
    hearing_left = models.CharField(max_length=50, blank=True)
    blood_pressure = models.CharField(
        max_length=20, blank=True, help_text="e.g., 120/80"
    )
    pulse = models.IntegerField(null=True, blank=True)

    # Assessment
    any_disability = models.BooleanField(default=False)
    disability_details = models.TextField(blank=True)
    fit_for_purpose = models.BooleanField(default=True)
    restrictions = models.TextField(
        blank=True, help_text="Any restrictions or limitations"
    )
    additional_notes = models.TextField(blank=True)

    # Certificate generation
    certificate_generated = models.BooleanField(default=False)
    certificate_number = models.CharField(max_length=50, blank=True, unique=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "medical_examinations"
        verbose_name = _("medical examination")
        verbose_name_plural = _("medical examinations")
        ordering = ["-exam_date"]
        indexes = [
            models.Index(fields=["patient", "exam_date"]),
            models.Index(fields=["exam_type"]),
            models.Index(fields=["certificate_number"]),
        ]

    def __str__(self):
        return f"{self.get_exam_type_display()} - {self.patient.get_full_name()}"

    def save(self, *args, **kwargs):
        if self.certificate_generated and not self.certificate_number:
            self.certificate_number = self._generate_certificate_number()
        super().save(*args, **kwargs)

    def _generate_certificate_number(self):
        """Generate unique certificate number"""
        from django.utils import timezone

        today = timezone.now().date()
        prefix = f"WS-CERT-{today.strftime('%Y%m%d')}"

        from django.db.models import Max

        last_cert = MedicalExamination.objects.filter(
            certificate_number__startswith=prefix
        ).aggregate(Max("certificate_number"))

        if last_cert["certificate_number__max"]:
            last_number = int(last_cert["certificate_number__max"].split("-")[-1])
            new_number = last_number + 1
        else:
            new_number = 1

        return f"{prefix}-{new_number:04d}"


class UltrasoundScan(models.Model):
    """
    Ultrasound scan records and reports
    """

    SCAN_TYPE_CHOICES = [
        ("obstetric", "Obstetric (Pregnancy)"),
        ("abdominal", "Abdominal"),
        ("pelvic", "Pelvic"),
        ("breast", "Breast"),
        ("thyroid", "Thyroid"),
        ("other", "Other"),
    ]

    scan_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visit = models.ForeignKey(
        Visit, on_delete=models.CASCADE, related_name="ultrasound_scans"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="ultrasound_scans"
    )
    scan_date = models.DateField(auto_now_add=True)
    scan_type = models.CharField(max_length=20, choices=SCAN_TYPE_CHOICES)

    # Obstetric specific
    gestational_age_weeks = models.IntegerField(null=True, blank=True)
    gestational_age_days = models.IntegerField(null=True, blank=True)

    # Clinical details
    indication = models.TextField(help_text="Reason for scan")
    findings = models.TextField(help_text="Ultrasound findings")
    impression = models.TextField(help_text="Clinical impression/conclusion")

    # Images
    images = models.JSONField(
        default=list, blank=True, help_text="List of image file paths"
    )

    # Performer
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    # Report
    report_generated = models.BooleanField(default=False)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "ultrasound_scans"
        verbose_name = _("ultrasound scan")
        verbose_name_plural = _("ultrasound scans")
        ordering = ["-scan_date"]
        indexes = [
            models.Index(fields=["patient", "scan_date"]),
            models.Index(fields=["scan_type"]),
        ]

    def __str__(self):
        return f"{self.get_scan_type_display()} - {self.patient.get_full_name()} - {self.scan_date}"


class WoundCare(models.Model):
    """
    Wound care assessment and treatment tracking
    """

    WOUND_TYPE_CHOICES = [
        ("surgical", "Surgical Wound"),
        ("traumatic", "Traumatic Wound"),
        ("ulcer", "Ulcer"),
        ("burn", "Burn"),
        ("pressure_sore", "Pressure Sore"),
        ("diabetic_ulcer", "Diabetic Ulcer"),
        ("other", "Other"),
    ]

    HEALING_STATUS_CHOICES = [
        ("deteriorating", "Deteriorating"),
        ("no_change", "No Change"),
        ("improving", "Improving"),
        ("healed", "Healed"),
    ]

    wound_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visit = models.ForeignKey(
        Visit, on_delete=models.CASCADE, related_name="wound_care_records"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="wound_care_records"
    )
    assessment_date = models.DateField(auto_now_add=True)

    # Initial assessment
    wound_date = models.DateField(help_text="Date wound first occurred/was identified")
    wound_location = models.CharField(max_length=200)
    wound_type = models.CharField(max_length=20, choices=WOUND_TYPE_CHOICES)

    # Wound dimensions
    wound_size_length = models.DecimalField(
        max_digits=5, decimal_places=1, help_text="in cm"
    )
    wound_size_width = models.DecimalField(
        max_digits=5, decimal_places=1, help_text="in cm"
    )
    wound_size_depth = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True, help_text="in cm"
    )

    # Wound characteristics
    wound_appearance = models.TextField(
        help_text="Describe wound bed, edges, surrounding skin"
    )
    exudate_type = models.CharField(
        max_length=100, blank=True, help_text="e.g., serous, purulent, sanguineous"
    )
    exudate_amount = models.CharField(
        max_length=50, blank=True, help_text="e.g., minimal, moderate, heavy"
    )
    surrounding_skin = models.TextField(blank=True)

    # Pain assessment
    pain_level = models.IntegerField(null=True, blank=True, help_text="Pain scale 0-10")

    # Treatment
    treatment_performed = models.TextField(help_text="Cleaning, debridement, etc.")
    dressing_type = models.CharField(max_length=200)

    # Photos
    images = models.JSONField(
        default=list, blank=True, help_text="Wound photos (before/after)"
    )

    # Next appointment
    next_dressing_date = models.DateField(null=True, blank=True)

    # Healing progress
    healing_status = models.CharField(
        max_length=20, choices=HEALING_STATUS_CHOICES, blank=True
    )

    # Performer
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "wound_care"
        verbose_name = _("wound care record")
        verbose_name_plural = _("wound care records")
        ordering = ["-assessment_date"]
        indexes = [
            models.Index(fields=["patient", "assessment_date"]),
            models.Index(fields=["wound_type"]),
            models.Index(fields=["healing_status"]),
        ]

    def __str__(self):
        return f"Wound Care - {self.patient.get_full_name()} - {self.wound_location}"


class FamilyPlanning(models.Model):
    """
    Family planning consultation and method tracking
    """

    METHOD_CHOICES = [
        ("pills", "Oral Contraceptive Pills"),
        ("injection", "Contraceptive Injection (Depo)"),
        ("implant", "Contraceptive Implant"),
        ("iud", "Intrauterine Device (IUD)"),
        ("condoms", "Condoms"),
        ("natural", "Natural Family Planning"),
        ("sterilization", "Sterilization"),
        ("other", "Other"),
    ]

    fp_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visit = models.ForeignKey(
        Visit, on_delete=models.CASCADE, related_name="family_planning_records"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="family_planning_records"
    )
    visit_date = models.DateField(auto_now_add=True)

    # Method information
    method = models.CharField(max_length=20, choices=METHOD_CHOICES)
    method_start_date = models.DateField(help_text="When patient started this method")
    next_appointment_date = models.DateField(null=True, blank=True)

    # Counseling
    counseling_provided = models.TextField(blank=True, help_text="Topics discussed")
    side_effects_discussed = models.BooleanField(default=True)
    side_effects_experienced = models.TextField(blank=True)

    # Vitals (important for hormonal methods)
    blood_pressure = models.CharField(max_length=20, blank=True)
    weight = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)

    # Additional notes
    additional_notes = models.TextField(blank=True)

    # Performer
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "family_planning"
        verbose_name = _("family planning record")
        verbose_name_plural = _("family planning records")
        ordering = ["-visit_date"]
        indexes = [
            models.Index(fields=["patient", "visit_date"]),
            models.Index(fields=["method"]),
        ]

    def __str__(self):
        return f"Family Planning - {self.patient.get_full_name()} - {self.get_method_display()}"
