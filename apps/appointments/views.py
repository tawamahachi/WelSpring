from datetime import timedelta

from django.utils import timezone

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from welspring.permissions import CanEditPatientRecords, CanViewPatientRecords

from .models import Appointment, AppointmentReminder, Queue
from .serializers import (
    AppointmentCreateSerializer,
    AppointmentListSerializer,
    AppointmentReminderSerializer,
    AppointmentSerializer,
    QueueListSerializer,
    QueueSerializer,
)


class AppointmentViewSet(viewsets.ModelViewSet):
    """
    API endpoint for appointment management

    list: Get all appointments
    create: Create new appointment
    retrieve: Get appointment details
    update: Update appointment
    partial_update: Partially update appointment
    destroy: Cancel appointment
    today: Get today's appointments
    upcoming: Get upcoming appointments
    check_in: Check in patient for appointment
    reschedule: Reschedule appointment
    stats: Get appointment statistics
    """

    queryset = Appointment.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = [
        "patient",
        "practitioner",
        "service_type",
        "status",
        "is_walk_in",
        "appointment_date",
    ]
    search_fields = [
        "patient__first_name",
        "patient__last_name",
        "patient__patient_number",
        "patient__phone_primary",
    ]
    ordering_fields = ["appointment_date", "appointment_time", "created_at"]
    ordering = ["appointment_date", "appointment_time"]

    def get_serializer_class(self):
        if self.action == "list":
            return AppointmentListSerializer
        elif self.action == "create":
            return AppointmentCreateSerializer
        return AppointmentSerializer

    def destroy(self, request, *args, **kwargs):
        """Cancel appointment instead of deleting"""
        appointment = self.get_object()
        appointment.cancel(reason=request.data.get("reason", "Cancelled by user"))
        return Response(
            {"message": "Appointment cancelled successfully"}, status=status.HTTP_200_OK
        )

    @action(detail=False, methods=["get"])
    def today(self, request):
        """Get today's appointments"""
        today = timezone.now().date()
        queryset = self.queryset.filter(appointment_date=today).exclude(
            status="cancelled"
        )

        # Optional filter by practitioner
        practitioner_id = request.query_params.get("practitioner")
        if practitioner_id:
            queryset = queryset.filter(practitioner_id=practitioner_id)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = AppointmentListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = AppointmentListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def upcoming(self, request):
        """Get upcoming appointments (next 7 days)"""
        today = timezone.now().date()
        next_week = today + timedelta(days=7)

        queryset = self.queryset.filter(
            appointment_date__range=[today, next_week],
            status__in=["scheduled", "confirmed"],
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = AppointmentListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = AppointmentListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def check_in(self, request, pk=None):
        """Check in patient for appointment"""
        appointment = self.get_object()

        if appointment.status != "scheduled" and appointment.status != "confirmed":
            return Response(
                {"error": "Only scheduled/confirmed appointments can be checked in"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        appointment.check_in()

        return Response(
            {
                "message": "Patient checked in successfully",
                "queue_number": Queue.objects.filter(appointment=appointment)
                .first()
                .queue_number,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        """Reschedule appointment"""
        appointment = self.get_object()
        new_date = request.data.get("appointment_date")
        new_time = request.data.get("appointment_time")

        if not new_date or not new_time:
            return Response(
                {"error": "Both appointment_date and appointment_time are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        appointment.appointment_date = new_date
        appointment.appointment_time = new_time
        appointment.status = "rescheduled"
        appointment.save()

        return Response(
            {
                "message": "Appointment rescheduled successfully",
                "appointment": AppointmentSerializer(appointment).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get appointment statistics"""
        today = timezone.now().date()

        stats = {
            "today": {
                "total": self.queryset.filter(appointment_date=today).count(),
                "scheduled": self.queryset.filter(
                    appointment_date=today, status="scheduled"
                ).count(),
                "confirmed": self.queryset.filter(
                    appointment_date=today, status="confirmed"
                ).count(),
                "checked_in": self.queryset.filter(
                    appointment_date=today, status="checked_in"
                ).count(),
                "completed": self.queryset.filter(
                    appointment_date=today, status="completed"
                ).count(),
                "no_show": self.queryset.filter(
                    appointment_date=today, status="no_show"
                ).count(),
                "walk_ins": self.queryset.filter(
                    appointment_date=today, is_walk_in=True
                ).count(),
            },
            "upcoming_7_days": self.queryset.filter(
                appointment_date__range=[today, today + timedelta(days=7)],
                status__in=["scheduled", "confirmed"],
            ).count(),
        }
        return Response(stats)


class QueueViewSet(viewsets.ModelViewSet):
    """
    API endpoint for queue management

    list: Get queue entries
    retrieve: Get queue entry details
    current: Get current queue (waiting patients)
    call_next: Call next patient in queue
    call_patient: Call specific patient
    update_status: Update queue entry status
    today_stats: Get today's queue statistics
    """

    queryset = Queue.objects.all()
    serializer_class = QueueSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["patient", "service_type", "priority", "status"]
    ordering_fields = ["created_at", "queue_number"]
    ordering = ["priority", "created_at"]

    def get_serializer_class(self):
        if self.action == "list" or self.action == "current":
            return QueueListSerializer
        return QueueSerializer

    @action(detail=False, methods=["get"])
    def current(self, request):
        """Get current queue (today's waiting patients)"""
        today = timezone.now().date()
        today_start = timezone.make_aware(
            timezone.datetime.combine(today, timezone.datetime.min.time())
        )
        today_end = timezone.make_aware(
            timezone.datetime.combine(today, timezone.datetime.max.time())
        )

        queryset = self.queryset.filter(
            created_at__range=(today_start, today_end), status__in=["waiting", "called"]
        )

        # Calculate wait times
        for queue_entry in queryset:
            if queue_entry.status == "waiting":
                queue_entry.calculate_wait_time()

        serializer = QueueListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["post"])
    def call_next(self, request):
        """Call next patient in queue"""
        today = timezone.now().date()
        today_start = timezone.make_aware(
            timezone.datetime.combine(today, timezone.datetime.min.time())
        )
        today_end = timezone.make_aware(
            timezone.datetime.combine(today, timezone.datetime.max.time())
        )

        # Get next waiting patient (prioritize urgent, then by creation time)
        next_patient = (
            self.queryset.filter(
                created_at__range=(today_start, today_end), status="waiting"
            )
            .order_by("-priority", "created_at")
            .first()
        )

        if not next_patient:
            return Response(
                {"message": "No patients waiting in queue"},
                status=status.HTTP_404_NOT_FOUND,
            )

        next_patient.call_patient()

        return Response(
            {
                "message": "Patient called successfully",
                "queue": QueueSerializer(next_patient).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def call_patient(self, request, pk=None):
        """Call specific patient"""
        queue_entry = self.get_object()

        if queue_entry.status != "waiting":
            return Response(
                {"error": "Patient is not waiting"}, status=status.HTTP_400_BAD_REQUEST
            )

        queue_entry.call_patient()

        return Response(
            {
                "message": "Patient called successfully",
                "queue": QueueSerializer(queue_entry).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def start_service(self, request, pk=None):
        """Mark service as in progress"""
        queue_entry = self.get_object()
        queue_entry.start_service()

        return Response(
            {"message": "Service started", "queue": QueueSerializer(queue_entry).data},
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def complete_service(self, request, pk=None):
        """Mark service as completed"""
        queue_entry = self.get_object()
        queue_entry.complete_service()

        return Response(
            {
                "message": "Service completed",
                "queue": QueueSerializer(queue_entry).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"])
    def today_stats(self, request):
        """Get today's queue statistics"""
        today = timezone.now().date()
        today_start = timezone.make_aware(
            timezone.datetime.combine(today, timezone.datetime.min.time())
        )
        today_end = timezone.make_aware(
            timezone.datetime.combine(today, timezone.datetime.max.time())
        )

        today_queue = self.queryset.filter(created_at__range=(today_start, today_end))

        stats = {
            "total_patients": today_queue.count(),
            "waiting": today_queue.filter(status="waiting").count(),
            "called": today_queue.filter(status="called").count(),
            "in_progress": today_queue.filter(status="in_progress").count(),
            "completed": today_queue.filter(status="completed").count(),
            "urgent": today_queue.filter(priority="urgent").count(),
        }

        # Calculate average wait time for completed patients
        completed = today_queue.filter(status="completed")
        if completed.exists():
            total_wait = sum(
                [
                    (q.called_at - q.created_at).total_seconds() / 60
                    for q in completed
                    if q.called_at
                ]
            )
            stats["average_wait_time_minutes"] = round(
                total_wait / completed.count(), 1
            )
        else:
            stats["average_wait_time_minutes"] = 0

        return Response(stats)


class AppointmentReminderViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint for viewing appointment reminders (read-only)

    list: Get all reminders
    retrieve: Get reminder details
    """

    queryset = AppointmentReminder.objects.all()
    serializer_class = AppointmentReminderSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["appointment", "reminder_type", "delivery_status"]
    ordering_fields = ["sent_at"]
    ordering = ["-sent_at"]
