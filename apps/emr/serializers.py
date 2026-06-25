from django.utils import timezone

from rest_framework import serializers

from apps.accounts.models import User
from apps.patients.models import Patient
from welspring.validators import InputSanitizationMixin, StrictValidationMixin

from .models import (
    ChronicMonitoring,
    LabTest,
    Prescription,
    PrescriptionItem,
    Referral,
    Visit,
)


class VisitSerializer(serializers.ModelSerializer):
    """Detailed serializer for Visit model"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    practitioner_name = serializers.CharField(
        source="practitioner.full_name", read_only=True
    )
    bmi = serializers.SerializerMethodField()
    prescription_count = serializers.SerializerMethodField()
    lab_test_count = serializers.SerializerMethodField()

    class Meta:
        model = Visit
        fields = "__all__"
        read_only_fields = ["visit_id", "created_at", "updated_at"]

    def get_bmi(self, obj):
        return obj.get_bmi()

    def get_prescription_count(self, obj):
        return obj.prescriptions.count()

    def get_lab_test_count(self, obj):
        return obj.lab_tests.count()


class VisitListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing visits"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    practitioner_name = serializers.CharField(
        source="practitioner.full_name", read_only=True
    )

    class Meta:
        model = Visit
        fields = [
            "visit_id",
            "patient",
            "patient_name",
            "patient_number",
            "visit_date",
            "visit_time",
            "visit_type",
            "practitioner",
            "practitioner_name",
            "chief_complaint",
            "diagnosis",
            "status",
        ]


class VisitCreateSerializer(
    InputSanitizationMixin, StrictValidationMixin, serializers.ModelSerializer
):
    """Serializer for creating visits"""

    diagnosis = serializers.CharField(required=False, allow_blank=True, default="")

    class Meta:
        model = Visit
        exclude = ["visit_id", "created_at", "updated_at", "practitioner"]

    def create(self, validated_data):
        # Set visit date and time to now if not provided
        if not validated_data.get("visit_date"):
            validated_data["visit_date"] = timezone.now().date()
        if not validated_data.get("visit_time"):
            validated_data["visit_time"] = timezone.now().time()

        # Set default diagnosis if not provided
        if not validated_data.get("diagnosis"):
            validated_data["diagnosis"] = "Pending"

        # Set practitioner from logged-in user
        request = self.context.get("request")
        if request and hasattr(request, "user"):
            validated_data["practitioner"] = request.user

        return super().create(validated_data)


class PrescriptionItemSerializer(serializers.ModelSerializer):
    """Serializer for prescription items"""

    is_fully_dispensed = serializers.SerializerMethodField()

    class Meta:
        model = PrescriptionItem
        fields = "__all__"
        read_only_fields = ["item_id", "created_at"]

    def get_is_fully_dispensed(self, obj):
        return obj.is_fully_dispensed()


class PrescriptionSerializer(serializers.ModelSerializer):
    """Detailed serializer for Prescription with items"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    prescribed_by_name = serializers.CharField(
        source="prescribed_by.full_name", read_only=True
    )
    dispensed_by_name = serializers.CharField(
        source="dispensed_by.full_name", read_only=True
    )
    items = PrescriptionItemSerializer(many=True, read_only=True)
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Prescription
        fields = "__all__"
        read_only_fields = [
            "prescription_id",
            "prescription_date",
            "created_at",
            "updated_at",
        ]

    def get_item_count(self, obj):
        return obj.items.count()


class PrescriptionListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing prescriptions"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    prescribed_by_name = serializers.CharField(
        source="prescribed_by.full_name", read_only=True
    )
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Prescription
        fields = [
            "prescription_id",
            "patient",
            "patient_name",
            "prescribed_by",
            "prescribed_by_name",
            "prescription_date",
            "status",
            "item_count",
        ]

    def get_item_count(self, obj):
        return obj.items.count()


class PrescriptionCreateSerializer(
    InputSanitizationMixin, StrictValidationMixin, serializers.ModelSerializer
):
    """Serializer for creating prescriptions with items"""

    items = PrescriptionItemSerializer(many=True, write_only=True)

    class Meta:
        model = Prescription
        fields = ["visit", "patient", "prescribed_by", "items"]

    def create(self, validated_data):
        items_data = validated_data.pop("items")
        prescription = Prescription.objects.create(**validated_data)

        # Create prescription items
        for item_data in items_data:
            PrescriptionItem.objects.create(prescription=prescription, **item_data)

        return prescription


class ChronicMonitoringSerializer(
    InputSanitizationMixin, StrictValidationMixin, serializers.ModelSerializer
):
    """Serializer for chronic disease monitoring records"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    bp_reading = serializers.SerializerMethodField()
    is_overdue = serializers.SerializerMethodField()

    class Meta:
        model = ChronicMonitoring
        fields = "__all__"
        read_only_fields = ["monitoring_id", "monitoring_date", "created_at"]

    def get_bp_reading(self, obj):
        if obj.bp_systolic and obj.bp_diastolic:
            return f"{obj.bp_systolic}/{obj.bp_diastolic}"
        return None

    def get_is_overdue(self, obj):
        """Check if next review is overdue"""
        if obj.next_review_date:
            return timezone.now().date() > obj.next_review_date
        return False


class ChronicMonitoringListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing chronic monitoring records"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    bp_reading = serializers.SerializerMethodField()

    class Meta:
        model = ChronicMonitoring
        fields = [
            "monitoring_id",
            "patient",
            "patient_name",
            "monitoring_date",
            "condition_type",
            "bp_reading",
            "glucose_fasting",
            "glucose_random",
            "control_status",
            "next_review_date",
        ]

    def get_bp_reading(self, obj):
        if obj.bp_systolic and obj.bp_diastolic:
            return f"{obj.bp_systolic}/{obj.bp_diastolic}"
        return None


class LabTestSerializer(serializers.ModelSerializer):
    """Serializer for lab tests"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    ordered_by_name = serializers.CharField(
        source="ordered_by.full_name", read_only=True
    )
    reviewed_by_name = serializers.CharField(
        source="reviewed_by.full_name", read_only=True
    )
    has_results = serializers.SerializerMethodField()
    results_file_url = serializers.SerializerMethodField()

    class Meta:
        model = LabTest
        fields = "__all__"
        read_only_fields = ["test_id", "test_date", "created_at", "updated_at"]
        # `results_file` is write-only so the raw MEDIA path is never returned;
        # clients fetch it through the authenticated `results_file_url`.
        extra_kwargs = {"results_file": {"write_only": True}}

    def get_has_results(self, obj):
        return bool(obj.results or obj.results_file)

    def get_results_file_url(self, obj):
        if not obj.results_file:
            return None
        request = self.context.get("request")
        from django.urls import reverse

        url = reverse("lab-test-download-results", kwargs={"pk": obj.pk})
        return request.build_absolute_uri(url) if request else url


class LabTestListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing lab tests"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    ordered_by_name = serializers.CharField(
        source="ordered_by.full_name", read_only=True
    )

    class Meta:
        model = LabTest
        fields = [
            "test_id",
            "patient",
            "patient_name",
            "test_date",
            "test_type",
            "status",
            "ordered_by",
            "ordered_by_name",
        ]


class ReferralSerializer(serializers.ModelSerializer):
    """Serializer for referrals"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    referred_by_name = serializers.CharField(
        source="referred_by.full_name", read_only=True
    )

    class Meta:
        model = Referral
        fields = "__all__"
        read_only_fields = ["referral_id", "referral_date", "created_at", "updated_at"]


class ReferralListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing referrals"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    referred_by_name = serializers.CharField(
        source="referred_by.full_name", read_only=True
    )

    class Meta:
        model = Referral
        fields = [
            "referral_id",
            "patient",
            "patient_name",
            "referral_date",
            "specialist_type",
            "facility_name",
            "status",
            "referred_by",
            "referred_by_name",
        ]
