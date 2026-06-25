from django.utils import timezone

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from welspring.permissions import (
    CanEditPatientRecords,
    CanRegisterPatient,
    CanViewPatientRecords,
)
from welspring.utils import serve_protected_file

from .models import Patient, PatientDocument, PatientNote
from .serializers import (
    PatientCreateSerializer,
    PatientDocumentSerializer,
    PatientListSerializer,
    PatientNoteSerializer,
    PatientSerializer,
)


class PatientViewSet(viewsets.ModelViewSet):
    """
    API endpoint for patient management

    list: Get all patients (with lightweight data)
    create: Register new patient
    retrieve: Get patient details
    update: Update patient
    partial_update: Partially update patient
    destroy: Deactivate patient
    search: Advanced patient search
    chronic_patients: Get all chronic patients
    overdue_chronic: Get chronic patients overdue for review
    """

    queryset = Patient.objects.all()
    # Demographics/registration: front-desk receptionists included; clinical EMR is gated
    # separately (CanViewPatientRecords) on the EMR endpoints.
    permission_classes = [CanRegisterPatient]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = [
        "status",
        "is_chronic_patient",
        "gender",
        "city",
        "medical_aid_provider",
    ]
    # NOTE: `national_id` is intentionally excluded — it is encrypted at rest, so a
    # SearchFilter `icontains` against the ciphertext always returns nothing.
    search_fields = [
        "first_name",
        "last_name",
        "patient_number",
        "phone_primary",
        "email",
    ]
    ordering_fields = ["created_at", "last_name", "patient_number", "date_of_birth"]
    ordering = ["-created_at"]

    def get_serializer_class(self):
        if self.action == "list":
            return PatientListSerializer
        elif self.action == "create":
            return PatientCreateSerializer
        return PatientSerializer

    def destroy(self, request, *args, **kwargs):
        """Deactivate patient instead of deleting"""
        patient = self.get_object()
        patient.status = "inactive"
        patient.save()
        return Response(
            {"message": "Patient deactivated successfully"}, status=status.HTTP_200_OK
        )

    @action(detail=False, methods=["get"])
    def chronic_patients(self, request):
        """Get all chronic patients"""
        queryset = self.queryset.filter(is_chronic_patient=True, status="active")
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = PatientListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = PatientListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get patient statistics"""
        today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)

        # Calculate stats
        total = self.queryset.count()
        active = self.queryset.filter(status="active").count()
        chronic = self.queryset.filter(status="active", is_chronic_patient=True).count()
        today = self.queryset.filter(created_at__gte=today_start).count()

        stats = {
            "total": total,
            "active": active,
            "chronic": chronic,
            "today": today,
        }
        return Response(stats)

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        """Get patient summary with related data counts"""
        patient = self.get_object()
        from apps.appointments.models import Appointment
        from apps.emr.models import Prescription, Visit

        summary = {
            "patient": PatientSerializer(patient).data,
            "total_appointments": Appointment.objects.filter(patient=patient).count(),
            "total_visits": Visit.objects.filter(patient=patient).count(),
            "total_prescriptions": Prescription.objects.filter(patient=patient).count(),
            "total_documents": PatientDocument.objects.filter(patient=patient).count(),
            "total_notes": PatientNote.objects.filter(patient=patient).count(),
        }
        return Response(summary)


class PatientDocumentViewSet(viewsets.ModelViewSet):
    """
    API endpoint for patient documents

    list: Get all documents (filterable by patient)
    create: Upload new document
    retrieve: Get document details
    update: Update document metadata
    partial_update: Partially update document
    destroy: Delete document
    """

    queryset = PatientDocument.objects.all()
    serializer_class = PatientDocumentSerializer
    permission_classes = [CanViewPatientRecords, CanEditPatientRecords]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["patient", "document_type"]
    ordering_fields = ["uploaded_at"]
    ordering = ["-uploaded_at"]

    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        """Stream the document file behind authentication (never via a public /media/ URL)."""
        document = self.get_object()
        return serve_protected_file(document.file, download_name=f"{document.title}")


class PatientNoteViewSet(viewsets.ModelViewSet):
    """
    API endpoint for patient notes

    list: Get all notes (filterable by patient)
    create: Create new note
    retrieve: Get note details
    update: Update note
    partial_update: Partially update note
    destroy: Delete note
    alerts: Get all alert notes
    """

    queryset = PatientNote.objects.all()
    serializer_class = PatientNoteSerializer
    permission_classes = [CanViewPatientRecords, CanEditPatientRecords]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["patient", "is_alert"]
    ordering_fields = ["created_at"]
    ordering = ["-created_at"]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=["get"])
    def alerts(self, request):
        """Get all alert notes"""
        queryset = self.queryset.filter(is_alert=True)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
