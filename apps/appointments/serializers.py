from django.utils import timezone

from rest_framework import serializers

from apps.accounts.serializers import UserSerializer
from apps.patients.serializers import PatientListSerializer

from .models import Appointment, AppointmentReminder, Queue


class AppointmentSerializer(serializers.ModelSerializer):
    """Detailed appointment serializer"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_phone = serializers.CharField(
        source="patient.phone_primary", read_only=True
    )
    practitioner_name = serializers.CharField(
        source="practitioner.full_name", read_only=True
    )
    created_by_name = serializers.CharField(
        source="created_by.full_name", read_only=True
    )
    is_today = serializers.SerializerMethodField()
    is_upcoming = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = "__all__"
        read_only_fields = [
            "appointment_id",
            "checked_in_at",
            "completed_at",
            "cancelled_at",
            "reminder_sent_at",
            "confirmation_sent_at",
            "created_at",
            "updated_at",
        ]

    def get_is_today(self, obj):
        return obj.appointment_date == timezone.now().date()

    def get_is_upcoming(self, obj):
        return obj.appointment_date > timezone.now().date()


class AppointmentListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing appointments"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    practitioner_name = serializers.CharField(
        source="practitioner.full_name", read_only=True
    )

    class Meta:
        model = Appointment
        fields = [
            "appointment_id",
            "patient",
            "patient_name",
            "patient_number",
            "appointment_date",
            "appointment_time",
            "service_type",
            "practitioner",
            "practitioner_name",
            "status",
            "is_walk_in",
        ]


class AppointmentCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating appointments"""

    class Meta:
        model = Appointment
        fields = [
            "patient",
            "appointment_date",
            "appointment_time",
            "service_type",
            "service_subtype",
            "practitioner",
            "notes",
            "special_requirements",
            "is_walk_in",
        ]

    def validate(self, data):
        """Check for appointment conflicts"""
        appointment_date = data.get("appointment_date")
        appointment_time = data.get("appointment_time")
        practitioner = data.get("practitioner")

        if appointment_date and appointment_time and practitioner:
            # Check for overlapping appointments
            from datetime import datetime, timedelta

            start_time = (
                datetime.combine(appointment_date, appointment_time)
                - timedelta(minutes=30)
            ).time()
            end_time = (
                datetime.combine(appointment_date, appointment_time)
                + timedelta(minutes=30)
            ).time()

            overlapping = Appointment.objects.filter(
                practitioner=practitioner,
                appointment_date=appointment_date,
                appointment_time__range=(start_time, end_time),
                status__in=["scheduled", "confirmed", "checked_in"],
            )

            if overlapping.exists():
                raise serializers.ValidationError(
                    f"Practitioner already has an appointment at this time"
                )

        return data

    def create(self, validated_data):
        request = self.context.get("request")
        if request and hasattr(request, "user"):
            validated_data["created_by"] = request.user
        return super().create(validated_data)


class QueueSerializer(serializers.ModelSerializer):
    """Queue entry serializer"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    appointment_id = serializers.UUIDField(
        source="appointment.appointment_id", read_only=True, allow_null=True
    )
    wait_time_minutes = serializers.SerializerMethodField()

    class Meta:
        model = Queue
        fields = "__all__"
        read_only_fields = [
            "queue_id",
            "queue_number",
            "created_at",
            "called_at",
            "in_progress_at",
            "completed_at",
            "estimated_wait_minutes",
        ]

    def get_wait_time_minutes(self, obj):
        """Calculate actual wait time"""
        if obj.status == "waiting":
            delta = timezone.now() - obj.created_at
            return int(delta.total_seconds() / 60)
        return None


class QueueListSerializer(serializers.ModelSerializer):
    """Lightweight queue serializer for display"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    wait_time = serializers.SerializerMethodField()

    class Meta:
        model = Queue
        fields = [
            "queue_id",
            "queue_number",
            "patient_name",
            "service_type",
            "priority",
            "status",
            "wait_time",
            "estimated_wait_minutes",
        ]

    def get_wait_time(self, obj):
        if obj.status == "waiting":
            delta = timezone.now() - obj.created_at
            minutes = int(delta.total_seconds() / 60)
            return f"{minutes} min"
        return None


class AppointmentReminderSerializer(serializers.ModelSerializer):
    """Appointment reminder serializer"""

    patient_name = serializers.CharField(
        source="appointment.patient.get_full_name", read_only=True
    )

    class Meta:
        model = AppointmentReminder
        fields = "__all__"
        read_only_fields = ["reminder_id", "created_at"]
