from rest_framework import serializers

from .models import FamilyPlanning, MedicalExamination, UltrasoundScan, WoundCare


class MedicalExaminationSerializer(serializers.ModelSerializer):
    """Serializer for medical examinations"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    examiner_name = serializers.CharField(source="examiner.full_name", read_only=True)
    exam_type_display = serializers.CharField(
        source="get_exam_type_display", read_only=True
    )
    result = serializers.SerializerMethodField()

    class Meta:
        model = MedicalExamination
        fields = "__all__"
        read_only_fields = [
            "exam_id",
            "exam_date",
            "certificate_number",
            "created_at",
            "updated_at",
        ]

    def get_result(self, obj):
        if not obj.fit_for_purpose:
            return "unfit"
        if obj.restrictions:
            return "conditional"
        return "fit"


class MedicalExaminationListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing medical examinations"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    exam_type_display = serializers.CharField(
        source="get_exam_type_display", read_only=True
    )
    examiner_name = serializers.CharField(
        source="examiner.get_full_name", read_only=True
    )
    result = serializers.SerializerMethodField()

    class Meta:
        model = MedicalExamination
        fields = [
            "exam_id",
            "patient",
            "patient_name",
            "exam_date",
            "exam_type",
            "exam_type_display",
            "fit_for_purpose",
            "certificate_generated",
            "certificate_number",
            "examiner_name",
            "result",
        ]

    def get_result(self, obj):
        if not obj.fit_for_purpose:
            return "unfit"
        if obj.restrictions:
            return "conditional"
        return "fit"


class UltrasoundScanSerializer(serializers.ModelSerializer):
    """Serializer for ultrasound scans"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    performed_by_name = serializers.CharField(
        source="performed_by.full_name", read_only=True
    )
    scan_type_display = serializers.CharField(
        source="get_scan_type_display", read_only=True
    )

    class Meta:
        model = UltrasoundScan
        fields = "__all__"
        read_only_fields = ["scan_id", "scan_date", "created_at", "updated_at"]


class UltrasoundScanListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing ultrasound scans"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    scan_type_display = serializers.CharField(
        source="get_scan_type_display", read_only=True
    )

    class Meta:
        model = UltrasoundScan
        fields = [
            "scan_id",
            "patient",
            "patient_name",
            "scan_date",
            "scan_type",
            "scan_type_display",
            "report_generated",
        ]


class WoundCareSerializer(serializers.ModelSerializer):
    """Serializer for wound care records"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    performed_by_name = serializers.CharField(
        source="performed_by.full_name", read_only=True
    )
    wound_type_display = serializers.CharField(
        source="get_wound_type_display", read_only=True
    )
    healing_status_display = serializers.CharField(
        source="get_healing_status_display", read_only=True
    )
    wound_area = serializers.SerializerMethodField()

    class Meta:
        model = WoundCare
        fields = "__all__"
        read_only_fields = ["wound_id", "assessment_date", "created_at"]

    def get_wound_area(self, obj):
        """Calculate wound area in square cm"""
        return float(obj.wound_size_length * obj.wound_size_width)


class WoundCareListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing wound care records"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    wound_type_display = serializers.CharField(
        source="get_wound_type_display", read_only=True
    )
    healing_status_display = serializers.CharField(
        source="get_healing_status_display", read_only=True
    )

    class Meta:
        model = WoundCare
        fields = [
            "wound_id",
            "patient",
            "patient_name",
            "assessment_date",
            "wound_location",
            "wound_type",
            "wound_type_display",
            "healing_status",
            "healing_status_display",
            "next_dressing_date",
        ]


class FamilyPlanningSerializer(serializers.ModelSerializer):
    """Serializer for family planning records"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    performed_by_name = serializers.CharField(
        source="performed_by.full_name", read_only=True
    )
    method_display = serializers.CharField(source="get_method_display", read_only=True)

    class Meta:
        model = FamilyPlanning
        fields = "__all__"
        read_only_fields = ["fp_id", "visit_date", "created_at"]


class FamilyPlanningListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing family planning records"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    method_display = serializers.CharField(source="get_method_display", read_only=True)

    class Meta:
        model = FamilyPlanning
        fields = [
            "fp_id",
            "patient",
            "patient_name",
            "visit_date",
            "method",
            "method_display",
            "method_start_date",
            "next_appointment_date",
        ]
