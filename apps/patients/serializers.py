from rest_framework import serializers

from welspring.validators import InputSanitizationMixin, StrictValidationMixin

from .models import Patient, PatientDocument, PatientNote


class PatientSerializer(
    InputSanitizationMixin, StrictValidationMixin, serializers.ModelSerializer
):
    """Serializer for Patient model"""

    age = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    chronic_conditions_display = serializers.SerializerMethodField()
    has_medical_aid = serializers.SerializerMethodField()

    class Meta:
        model = Patient
        fields = "__all__"
        read_only_fields = ["patient_number", "created_at", "updated_at"]

    def get_age(self, obj):
        return obj.get_age()

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_chronic_conditions_display(self, obj):
        return obj.get_chronic_conditions_display()

    def get_has_medical_aid(self, obj):
        return obj.has_medical_aid()


class PatientListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing patients"""

    age = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = Patient
        fields = [
            "patient_id",
            "patient_number",
            "full_name",
            "age",
            "gender",
            "phone_primary",
            "is_chronic_patient",
            "status",
            "created_at",
        ]

    def get_age(self, obj):
        return obj.get_age()

    def get_full_name(self, obj):
        return obj.get_full_name()


class PatientCreateSerializer(
    InputSanitizationMixin, StrictValidationMixin, serializers.ModelSerializer
):
    """Serializer for creating patients"""

    class Meta:
        model = Patient
        exclude = ["patient_number", "created_at", "updated_at", "created_by"]

    def create(self, validated_data):
        # Set created_by from request user
        request = self.context.get("request")
        if request and hasattr(request, "user"):
            validated_data["created_by"] = request.user
        return super().create(validated_data)


class PatientDocumentSerializer(serializers.ModelSerializer):
    """Serializer for patient documents"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    uploaded_by_name = serializers.CharField(
        source="uploaded_by.full_name", read_only=True
    )
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = PatientDocument
        fields = "__all__"
        read_only_fields = ["document_id", "file_size", "uploaded_at", "uploaded_by"]
        # `file` is write-only: uploads are accepted, but the raw MEDIA path is never
        # returned. Clients fetch the file through the authenticated `download_url`.
        extra_kwargs = {"file": {"write_only": True}}

    def get_download_url(self, obj):
        request = self.context.get("request")
        from django.urls import reverse

        url = reverse("patient-document-download", kwargs={"pk": obj.pk})
        return request.build_absolute_uri(url) if request else url


class PatientNoteSerializer(serializers.ModelSerializer):
    """Serializer for patient notes"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    created_by_name = serializers.CharField(
        source="created_by.full_name", read_only=True
    )

    class Meta:
        model = PatientNote
        fields = "__all__"
        read_only_fields = ["note_id", "created_at", "updated_at", "created_by"]

    def create(self, validated_data):
        request = self.context.get("request")
        if request and hasattr(request, "user"):
            validated_data["created_by"] = request.user
        return super().create(validated_data)
