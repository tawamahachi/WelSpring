from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.html import escape as html_escape

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from welspring.permissions import (
    CanCreateServiceVisit,
    CanDispenseMedication,
    CanEditPatientRecords,
    CanPrescribe,
    CanViewPatientRecords,
)
from welspring.utils import serve_protected_file

from .models import (
    ChronicMonitoring,
    LabTest,
    Prescription,
    PrescriptionItem,
    Referral,
    Visit,
)
from .serializers import (
    ChronicMonitoringListSerializer,
    ChronicMonitoringSerializer,
    LabTestListSerializer,
    LabTestSerializer,
    PrescriptionCreateSerializer,
    PrescriptionItemSerializer,
    PrescriptionListSerializer,
    PrescriptionSerializer,
    ReferralListSerializer,
    ReferralSerializer,
    VisitCreateSerializer,
    VisitListSerializer,
    VisitSerializer,
)


class VisitViewSet(viewsets.ModelViewSet):
    """
    API endpoint for medical visits/consultations

    list: Get all visits
    create: Create new visit
    retrieve: Get visit details
    update: Update visit
    partial_update: Partially update visit
    destroy: Delete visit
    today: Get today's visits
    by_patient: Get visits for specific patient
    stats: Get visit statistics
    complete_visit: Mark visit as completed
    """

    queryset = Visit.objects.all()
    permission_classes = [CanViewPatientRecords, CanCreateServiceVisit]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["patient", "visit_type", "status", "practitioner", "visit_date"]
    search_fields = [
        "patient__first_name",
        "patient__last_name",
        "patient__patient_number",
        "chief_complaint",
        "diagnosis",
    ]
    ordering_fields = ["visit_date", "visit_time", "created_at"]
    ordering = ["-visit_date", "-visit_time"]

    def get_serializer_class(self):
        if self.action == "list":
            return VisitListSerializer
        elif self.action == "create":
            return VisitCreateSerializer
        return VisitSerializer

    @action(detail=False, methods=["get"])
    def today(self, request):
        """Get today's visits"""
        today = timezone.now().date()
        queryset = self.queryset.filter(visit_date=today)

        # Optional filtering by practitioner
        practitioner = request.query_params.get("practitioner")
        if practitioner:
            queryset = queryset.filter(practitioner_id=practitioner)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = VisitListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = VisitListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get visits for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = VisitSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = VisitSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get visit statistics"""
        today = timezone.now().date()
        from datetime import timedelta

        start_of_week = today - timedelta(days=today.weekday())
        start_of_month = today.replace(day=1)

        stats = {
            "today": {
                "total": self.queryset.filter(visit_date=today).count(),
                "in_progress": self.queryset.filter(
                    visit_date=today, status="in_progress"
                ).count(),
                "completed": self.queryset.filter(
                    visit_date=today, status="completed"
                ).count(),
            },
            "week": self.queryset.filter(visit_date__gte=start_of_week).count(),
            "month": self.queryset.filter(visit_date__gte=start_of_month).count(),
            "by_type": {},
            "total_all_time": self.queryset.count(),
        }

        # Count by visit type
        visit_types = self.queryset.values("visit_type").annotate(
            count=Count("visit_id")
        )
        for vtype in visit_types:
            stats["by_type"][vtype["visit_type"]] = vtype["count"]

        return Response(stats)

    @action(detail=True, methods=["post"])
    def complete_visit(self, request, pk=None):
        """Mark visit as completed"""
        visit = self.get_object()
        visit.status = "completed"
        visit.save()

        return Response(
            {
                "message": "Visit marked as completed",
                "visit": VisitSerializer(visit).data,
            }
        )

    @action(detail=True, methods=["get"])
    def print(self, request, pk=None):
        """Get printable visit summary with full details"""
        from django.http import HttpResponse

        visit = self.get_object()

        # Format vital signs
        vital_signs_html = ""
        if visit.vital_signs:
            vitals = visit.vital_signs
            vital_items = []
            if vitals.get("blood_pressure"):
                vital_items.append(
                    f"<tr><td>Blood Pressure</td><td>{vitals['blood_pressure']} mmHg</td></tr>"
                )
            if vitals.get("pulse"):
                vital_items.append(
                    f"<tr><td>Pulse</td><td>{vitals['pulse']} bpm</td></tr>"
                )
            if vitals.get("temperature"):
                vital_items.append(
                    f"<tr><td>Temperature</td><td>{vitals['temperature']} °C</td></tr>"
                )
            if vitals.get("respiratory_rate"):
                vital_items.append(
                    f"<tr><td>Respiratory Rate</td><td>{vitals['respiratory_rate']} /min</td></tr>"
                )
            if vitals.get("weight"):
                vital_items.append(
                    f"<tr><td>Weight</td><td>{vitals['weight']} kg</td></tr>"
                )
            if vitals.get("height"):
                vital_items.append(
                    f"<tr><td>Height</td><td>{vitals['height']} cm</td></tr>"
                )
            if vitals.get("spo2"):
                vital_items.append(f"<tr><td>SpO2</td><td>{vitals['spo2']}%</td></tr>")
            if vitals.get("glucose"):
                vital_items.append(
                    f"<tr><td>Blood Glucose</td><td>{vitals['glucose']} mg/dL</td></tr>"
                )
            if vital_items:
                vital_signs_html = f"""
                <div class="section">
                    <h3>Vital Signs</h3>
                    <table class="vitals-table">
                        {''.join(vital_items)}
                    </table>
                </div>
                """

        # Get prescriptions for this visit
        prescriptions_html = ""
        prescriptions = visit.prescriptions.all()
        if prescriptions.exists():
            prescription_items = []
            for rx in prescriptions:
                for item in rx.items.all():
                    prescription_items.append(
                        f"""
                        <tr>
                            <td>{item.medication_name}</td>
                            <td>{item.dosage}</td>
                            <td>{item.frequency}</td>
                            <td>{item.duration}</td>
                            <td>{item.quantity}</td>
                        </tr>
                    """
                    )
            if prescription_items:
                prescriptions_html = f"""
                <div class="section">
                    <h3>Prescriptions</h3>
                    <table>
                        <thead>
                            <tr>
                                <th>Medication</th>
                                <th>Dosage</th>
                                <th>Frequency</th>
                                <th>Duration</th>
                                <th>Quantity</th>
                            </tr>
                        </thead>
                        <tbody>
                            {''.join(prescription_items)}
                        </tbody>
                    </table>
                </div>
                """

        # Format follow-up info
        follow_up_html = ""
        if visit.follow_up_date or visit.follow_up_instructions:
            follow_up_items = []
            if visit.follow_up_date:
                follow_up_items.append(
                    f"<p><strong>Follow-up Date:</strong> {visit.follow_up_date.strftime('%d %B %Y')}</p>"
                )
            if visit.follow_up_instructions:
                follow_up_items.append(
                    f"<p><strong>Instructions:</strong> {visit.follow_up_instructions}</p>"
                )
            follow_up_html = f"""
            <div class="section">
                <h3>Follow-up</h3>
                {''.join(follow_up_items)}
            </div>
            """

        practitioner_name = (
            visit.practitioner.get_full_name() if visit.practitioner else "N/A"
        )

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Visit Summary - {visit.patient.get_full_name()}</title>
            <style>
                body {{
                    font-family: 'Segoe UI', Arial, sans-serif;
                    margin: 0;
                    padding: 20px;
                    background: white;
                    font-size: 12pt;
                    line-height: 1.4;
                }}
                .header {{
                    text-align: center;
                    border-bottom: 2px solid #10b981;
                    padding-bottom: 15px;
                    margin-bottom: 20px;
                }}
                .header h1 {{
                    color: #10b981;
                    margin: 0;
                    font-size: 24pt;
                }}
                .header p {{
                    margin: 5px 0;
                    color: #666;
                }}
                .patient-info {{
                    background: #f0fdf4;
                    padding: 15px;
                    border-radius: 8px;
                    margin-bottom: 20px;
                }}
                .patient-info h2 {{
                    margin: 0 0 10px 0;
                    color: #166534;
                    font-size: 14pt;
                }}
                .info-grid {{
                    display: grid;
                    grid-template-columns: repeat(2, 1fr);
                    gap: 10px;
                }}
                .info-item {{
                    display: flex;
                }}
                .info-item label {{
                    font-weight: bold;
                    color: #666;
                    width: 120px;
                }}
                .section {{
                    margin-bottom: 20px;
                    page-break-inside: avoid;
                }}
                .section h3 {{
                    color: #166534;
                    border-bottom: 1px solid #ddd;
                    padding-bottom: 5px;
                    margin-bottom: 10px;
                    font-size: 12pt;
                }}
                .section p {{
                    margin: 8px 0;
                    white-space: pre-wrap;
                }}
                table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin-top: 10px;
                }}
                table th, table td {{
                    border: 1px solid #ddd;
                    padding: 8px;
                    text-align: left;
                }}
                table th {{
                    background: #f0fdf4;
                    font-weight: bold;
                }}
                .vitals-table {{
                    width: auto;
                }}
                .vitals-table td:first-child {{
                    font-weight: bold;
                    width: 150px;
                }}
                .footer {{
                    margin-top: 40px;
                    padding-top: 20px;
                    border-top: 1px solid #ddd;
                }}
                .signature-line {{
                    margin-top: 40px;
                    display: flex;
                    justify-content: space-between;
                }}
                .signature-box {{
                    text-align: center;
                    width: 200px;
                }}
                .signature-box .line {{
                    border-top: 1px solid #333;
                    margin-bottom: 5px;
                }}
                @media print {{
                    body {{ margin: 0; padding: 15px; }}
                    .no-print {{ display: none; }}
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>WelSpring Medical Centre</h1>
                <p>Quality Healthcare for Everyone</p>
                <p>Tel: +27 11 123 4567 | Email: info@welspring.co.za</p>
            </div>

            <div class="patient-info">
                <h2>Patient Information</h2>
                <div class="info-grid">
                    <div class="info-item">
                        <label>Patient Name:</label>
                        <span>{visit.patient.get_full_name()}</span>
                    </div>
                    <div class="info-item">
                        <label>Patient ID:</label>
                        <span>{visit.patient.patient_number}</span>
                    </div>
                    <div class="info-item">
                        <label>Visit Date:</label>
                        <span>{visit.visit_date.strftime('%d %B %Y')}</span>
                    </div>
                    <div class="info-item">
                        <label>Visit Time:</label>
                        <span>{visit.visit_time.strftime('%H:%M')}</span>
                    </div>
                    <div class="info-item">
                        <label>Visit Type:</label>
                        <span>{visit.get_visit_type_display()}</span>
                    </div>
                    <div class="info-item">
                        <label>Practitioner:</label>
                        <span>{practitioner_name}</span>
                    </div>
                </div>
            </div>

            <div class="section">
                <h3>Chief Complaint</h3>
                <p>{html_escape(visit.chief_complaint)}</p>
            </div>

            {f'''<div class="section">
                <h3>History of Present Illness</h3>
                <p>{html_escape(visit.history_present_illness)}</p>
            </div>''' if visit.history_present_illness else ''}

            {vital_signs_html}

            {f'''<div class="section">
                <h3>Physical Examination</h3>
                <p>{html_escape(visit.physical_examination)}</p>
            </div>''' if visit.physical_examination else ''}

            <div class="section">
                <h3>Diagnosis</h3>
                <p>{html_escape(visit.diagnosis)}</p>
            </div>

            {f'''<div class="section">
                <h3>Assessment & Plan</h3>
                <p>{html_escape(visit.assessment_plan)}</p>
            </div>''' if visit.assessment_plan else ''}

            {prescriptions_html}

            {follow_up_html}

            {f'''<div class="section">
                <h3>Additional Notes</h3>
                <p>{html_escape(visit.visit_notes)}</p>
            </div>''' if visit.visit_notes else ''}

            <div class="footer">
                <div class="signature-line">
                    <div class="signature-box">
                        <div class="line"></div>
                        <p>Practitioner Signature</p>
                        <p><strong>{practitioner_name}</strong></p>
                    </div>
                    <div class="signature-box">
                        <div class="line"></div>
                        <p>Date</p>
                    </div>
                </div>
            </div>

            <script>
                window.onload = function() {{
                    window.print();
                }};
            </script>
        </body>
        </html>
        """
        return HttpResponse(html_content, content_type="text/html")


class PrescriptionViewSet(viewsets.ModelViewSet):
    """
    API endpoint for prescriptions

    list: Get all prescriptions
    create: Create new prescription with items
    retrieve: Get prescription details with items
    update: Update prescription
    partial_update: Partially update prescription
    destroy: Delete prescription
    pending: Get pending prescriptions
    dispense: Dispense prescription
    partially_dispense: Partially dispense prescription
    by_patient: Get patient's prescriptions
    """

    queryset = Prescription.objects.all()
    permission_classes = [CanViewPatientRecords]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["patient", "status", "prescribed_by", "prescription_date"]
    ordering_fields = ["prescription_date", "created_at"]
    ordering = ["-prescription_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return PrescriptionListSerializer
        elif self.action == "create":
            return PrescriptionCreateSerializer
        return PrescriptionSerializer

    def get_permissions(self):
        """Prescribing requires CanPrescribe, dispensing requires CanDispenseMedication"""
        if self.action == "create":
            return [CanPrescribe()]
        elif self.action in ["dispense", "partially_dispense"]:
            return [CanDispenseMedication()]
        return super().get_permissions()

    @action(detail=False, methods=["get"])
    def pending(self, request):
        """Get pending prescriptions (not yet dispensed)"""
        queryset = self.queryset.filter(status="pending")

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = PrescriptionListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = PrescriptionListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def dispense(self, request, pk=None):
        """Dispense prescription - marks all items as fully dispensed"""
        prescription = self.get_object()

        if prescription.status == "dispensed":
            return Response(
                {"error": "Prescription already dispensed"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Mark all items as fully dispensed
        for item in prescription.items.all():
            item.quantity_dispensed = item.quantity_prescribed
            item.save()

        # Update prescription status
        prescription.status = "dispensed"
        prescription.dispensed_by = request.user
        prescription.dispensed_at = timezone.now()
        prescription.save()

        return Response(
            {
                "message": "Prescription dispensed successfully",
                "prescription": PrescriptionSerializer(prescription).data,
            }
        )

    @action(detail=True, methods=["post"])
    def partially_dispense(self, request, pk=None):
        """
        Partially dispense prescription
        Expects: { "items": [{"item_id": 1, "quantity": 10}, ...] }
        """
        prescription = self.get_object()
        items_data = request.data.get("items", [])

        if not items_data:
            return Response(
                {"error": "Items data required"}, status=status.HTTP_400_BAD_REQUEST
            )

        # Update quantities dispensed
        for item_data in items_data:
            item_id = item_data.get("item_id")
            quantity = item_data.get("quantity", 0)

            try:
                item = prescription.items.get(item_id=item_id)
                item.quantity_dispensed += quantity
                # Don't exceed prescribed quantity
                if item.quantity_dispensed > item.quantity_prescribed:
                    item.quantity_dispensed = item.quantity_prescribed
                item.save()
            except PrescriptionItem.DoesNotExist:
                continue

        # Check if all items are fully dispensed
        all_dispensed = all(
            item.is_fully_dispensed() for item in prescription.items.all()
        )

        if all_dispensed:
            prescription.status = "dispensed"
        else:
            prescription.status = "partially_dispensed"

        prescription.dispensed_by = request.user
        prescription.dispensed_at = timezone.now()
        prescription.save()

        return Response(
            {
                "message": "Prescription partially dispensed",
                "prescription": PrescriptionSerializer(prescription).data,
            }
        )

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get prescriptions for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = PrescriptionSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = PrescriptionSerializer(queryset, many=True)
        return Response(serializer.data)


class ChronicMonitoringViewSet(viewsets.ModelViewSet):
    """
    API endpoint for chronic disease monitoring

    list: Get all monitoring records
    create: Create new monitoring record
    retrieve: Get monitoring record details
    update: Update monitoring record
    partial_update: Partially update monitoring record
    destroy: Delete monitoring record
    overdue_reviews: Get patients overdue for chronic review
    by_patient: Get patient's monitoring history
    trends: Get trends for patient's chronic condition
    """

    queryset = ChronicMonitoring.objects.all()
    permission_classes = [CanViewPatientRecords, CanEditPatientRecords]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = [
        "patient",
        "condition_type",
        "control_status",
        "monitoring_date",
    ]
    ordering_fields = ["monitoring_date", "created_at"]
    ordering = ["-monitoring_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return ChronicMonitoringListSerializer
        return ChronicMonitoringSerializer

    @action(detail=False, methods=["get"])
    def overdue_reviews(self, request):
        """Get patients overdue for chronic review"""
        today = timezone.now().date()
        queryset = self.queryset.filter(next_review_date__lt=today).order_by(
            "next_review_date"
        )

        # Get unique patients (latest record for each)
        patient_ids = queryset.values_list("patient_id", flat=True).distinct()
        latest_records = []
        for patient_id in patient_ids:
            latest = self.queryset.filter(patient_id=patient_id).first()
            if latest and latest.next_review_date and latest.next_review_date < today:
                latest_records.append(latest)

        serializer = ChronicMonitoringListSerializer(latest_records, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get monitoring history for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ChronicMonitoringSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = ChronicMonitoringSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def trends(self, request):
        """Get trends for patient's chronic condition"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Get last 12 records for trending
        records = self.queryset.filter(patient_id=patient_id)[:12]

        trend_data = {
            "patient_id": patient_id,
            "records_count": records.count(),
            "bp_trends": [],
            "glucose_trends": [],
            "weight_trends": [],
        }

        for record in reversed(list(records)):
            # BP trends
            if record.bp_systolic and record.bp_diastolic:
                trend_data["bp_trends"].append(
                    {
                        "date": record.monitoring_date,
                        "systolic": record.bp_systolic,
                        "diastolic": record.bp_diastolic,
                    }
                )

            # Glucose trends
            if record.glucose_fasting or record.glucose_random:
                trend_data["glucose_trends"].append(
                    {
                        "date": record.monitoring_date,
                        "fasting": (
                            float(record.glucose_fasting)
                            if record.glucose_fasting
                            else None
                        ),
                        "random": (
                            float(record.glucose_random)
                            if record.glucose_random
                            else None
                        ),
                    }
                )

            # Weight trends
            if record.weight:
                trend_data["weight_trends"].append(
                    {
                        "date": record.monitoring_date,
                        "weight": float(record.weight),
                        "bmi": float(record.bmi) if record.bmi else None,
                    }
                )

        return Response(trend_data)


class LabTestViewSet(viewsets.ModelViewSet):
    """
    API endpoint for laboratory tests

    list: Get all lab tests
    create: Order new lab test
    retrieve: Get lab test details
    update: Update lab test
    partial_update: Partially update lab test
    destroy: Delete lab test
    pending: Get pending lab tests
    add_results: Add test results
    by_patient: Get patient's lab tests
    """

    queryset = LabTest.objects.all()
    permission_classes = [CanViewPatientRecords, CanEditPatientRecords]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["patient", "test_type", "status", "ordered_by", "test_date"]
    ordering_fields = ["test_date", "created_at"]
    ordering = ["-test_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return LabTestListSerializer
        return LabTestSerializer

    @action(detail=False, methods=["get"])
    def pending(self, request):
        """Get pending lab tests (not yet resulted)"""
        queryset = self.queryset.exclude(status="results_received")

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = LabTestListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = LabTestListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def download_results(self, request, pk=None):
        """Stream the uploaded lab-result file behind authentication (never via a public /media/ URL)."""
        lab_test = self.get_object()
        return serve_protected_file(
            lab_test.results_file,
            download_name=f"{lab_test.get_test_type_display()}-{lab_test.test_date}",
        )

    @action(detail=True, methods=["post"])
    def add_results(self, request, pk=None):
        """
        Add lab test results
        Expects: { "results": "...", "abnormal_flags": "...", "status": "results_received" }
        """
        lab_test = self.get_object()

        # Update results
        lab_test.results = request.data.get("results", lab_test.results)
        lab_test.abnormal_flags = request.data.get(
            "abnormal_flags", lab_test.abnormal_flags
        )
        lab_test.status = request.data.get("status", "results_received")
        lab_test.reviewed_by = request.user
        lab_test.reviewed_at = timezone.now()
        lab_test.save()

        return Response(
            {
                "message": "Lab test results added successfully",
                "lab_test": LabTestSerializer(lab_test).data,
            }
        )

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get lab tests for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = LabTestSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = LabTestSerializer(queryset, many=True)
        return Response(serializer.data)


class ReferralViewSet(viewsets.ModelViewSet):
    """
    API endpoint for referrals

    list: Get all referrals
    create: Create new referral
    retrieve: Get referral details
    update: Update referral
    partial_update: Partially update referral
    destroy: Delete referral
    pending: Get pending referrals
    by_patient: Get patient's referrals
    """

    queryset = Referral.objects.all()
    permission_classes = [CanViewPatientRecords, CanEditPatientRecords]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = [
        "patient",
        "status",
        "specialist_type",
        "referred_by",
        "referral_date",
    ]
    search_fields = ["specialist_type", "facility_name", "reason_for_referral"]
    ordering_fields = ["referral_date", "created_at"]
    ordering = ["-referral_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return ReferralListSerializer
        return ReferralSerializer

    @action(detail=False, methods=["get"])
    def pending(self, request):
        """Get pending referrals"""
        queryset = self.queryset.filter(status="pending")

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ReferralListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = ReferralListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get referrals for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ReferralSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = ReferralSerializer(queryset, many=True)
        return Response(serializer.data)
