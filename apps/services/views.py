from django.db.models import Count
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils import timezone

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from welspring.permissions import (
    CanCreateServiceVisit,
    CanEditPatientRecords,
    CanViewPatientRecords,
)

from .models import FamilyPlanning, MedicalExamination, UltrasoundScan, WoundCare
from .serializers import (
    FamilyPlanningListSerializer,
    FamilyPlanningSerializer,
    MedicalExaminationListSerializer,
    MedicalExaminationSerializer,
    UltrasoundScanListSerializer,
    UltrasoundScanSerializer,
    WoundCareListSerializer,
    WoundCareSerializer,
)


class MedicalExaminationViewSet(viewsets.ModelViewSet):
    """
    API endpoint for medical examinations

    list: Get all medical examinations
    create: Create new examination
    retrieve: Get examination details
    update: Update examination
    partial_update: Partially update examination
    destroy: Delete examination
    by_patient: Get patient's examination history
    generate_certificate: Generate certificate for examination
    pending_certificates: Get examinations without certificates
    """

    queryset = MedicalExamination.objects.all()
    permission_classes = [CanViewPatientRecords, CanCreateServiceVisit]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = [
        "patient",
        "exam_type",
        "examiner",
        "exam_date",
        "fit_for_purpose",
    ]
    search_fields = [
        "patient__first_name",
        "patient__last_name",
        "certificate_number",
        "requesting_organization",
    ]
    ordering_fields = ["exam_date", "created_at"]
    ordering = ["-exam_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return MedicalExaminationListSerializer
        return MedicalExaminationSerializer

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get medical examination statistics"""
        today = timezone.now().date()
        start_of_month = today.replace(day=1)

        total = self.queryset.count()
        fit = self.queryset.filter(fit_for_purpose=True, restrictions="").count()
        conditional = (
            self.queryset.filter(fit_for_purpose=True).exclude(restrictions="").count()
        )
        unfit = self.queryset.filter(fit_for_purpose=False).count()
        month = self.queryset.filter(exam_date__gte=start_of_month).count()

        return Response(
            {
                "total": total,
                "fit": fit,
                "conditional": conditional,
                "unfit": unfit,
                "month": month,
            }
        )

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get medical examinations for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = MedicalExaminationSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = MedicalExaminationSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def generate_certificate(self, request, pk=None):
        """Generate certificate for medical examination"""
        exam = self.get_object()

        if exam.certificate_generated:
            return Response(
                {
                    "error": "Certificate already generated",
                    "certificate_number": exam.certificate_number,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        exam.certificate_generated = True
        exam.save()

        return Response(
            {
                "message": "Certificate generated successfully",
                "certificate_number": exam.certificate_number,
                "examination": MedicalExaminationSerializer(exam).data,
            }
        )

    @action(detail=False, methods=["get"])
    def pending_certificates(self, request):
        """Get examinations that need certificates"""
        queryset = self.queryset.filter(
            certificate_generated=False, fit_for_purpose=True
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = MedicalExaminationListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = MedicalExaminationListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def print_certificate(self, request, pk=None):
        """Generate printable certificate HTML"""
        exam = self.get_object()
        serializer = MedicalExaminationSerializer(exam)

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Medical Certificate - {exam.certificate_number or 'Pending'}</title>
            <style>
                body {{ font-family: Arial, sans-serif; padding: 40px; max-width: 800px; margin: 0 auto; }}
                .header {{ text-align: center; border-bottom: 2px solid #0066cc; padding-bottom: 20px; margin-bottom: 30px; }}
                .header h1 {{ color: #0066cc; margin-bottom: 5px; }}
                .header p {{ color: #666; margin: 5px 0; }}
                .certificate-title {{ text-align: center; font-size: 24px; font-weight: bold; margin: 30px 0; }}
                .certificate-number {{ text-align: center; color: #666; margin-bottom: 30px; }}
                .content {{ line-height: 1.8; }}
                .field {{ margin: 15px 0; }}
                .field label {{ font-weight: bold; display: inline-block; width: 200px; }}
                .conclusion {{ background: {'#d4edda' if exam.fit_for_purpose else '#f8d7da'}; 
                             padding: 20px; border-radius: 8px; margin: 30px 0; text-align: center; }}
                .conclusion h3 {{ color: {'#155724' if exam.fit_for_purpose else '#721c24'}; margin: 0; }}
                .signature {{ margin-top: 50px; }}
                .signature-line {{ border-top: 1px solid #000; width: 250px; margin-top: 50px; padding-top: 5px; }}
                @media print {{ body {{ padding: 20px; }} }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>WELLSPRING CLINIC</h1>
                <p>Medical Excellence & Compassionate Care</p>
                <p>Tel: +xxx-xxx-xxxx | Email: info@wellspringclinic.com</p>
            </div>
            
            <div class="certificate-title">MEDICAL FITNESS CERTIFICATE</div>
            <div class="certificate-number">Certificate No: {exam.certificate_number or 'PENDING'}</div>
            
            <div class="content">
                <p>This is to certify that:</p>
                
                <div class="field"><label>Name:</label> {exam.patient.get_full_name()}</div>
                <div class="field"><label>Date of Birth:</label> {exam.patient.date_of_birth or 'N/A'}</div>
                <div class="field"><label>Gender:</label> {exam.patient.gender.title() if exam.patient.gender else 'N/A'}</div>
                
                <p style="margin-top: 30px;">Was examined on <strong>{exam.exam_date}</strong> for the purpose of:</p>
                <div class="field"><label>Examination Type:</label> {exam.get_exam_type_display()}</div>
                <div class="field"><label>Requesting Organization:</label> {exam.requesting_organization or 'N/A'}</div>
                
                <h4 style="margin-top: 30px;">Physical Examination Findings:</h4>
                <div class="field"><label>Blood Pressure:</label> {exam.blood_pressure or 'N/A'}</div>
                <div class="field"><label>Pulse:</label> {exam.pulse or 'N/A'} bpm</div>
                <div class="field"><label>Vision (R/L):</label> {exam.vision_right or 'N/A'} / {exam.vision_left or 'N/A'}</div>
                
                <div class="conclusion">
                    <h3>{'✓ FIT FOR PURPOSE' if exam.fit_for_purpose else '✗ NOT FIT FOR PURPOSE'}</h3>
                </div>
                
                {'<div class="field"><label>Restrictions:</label> ' + exam.restrictions + '</div>' if exam.restrictions else ''}
                
                <div class="signature">
                    <div class="signature-line">
                        Examining Doctor: {exam.examiner.get_full_name() if exam.examiner else 'N/A'}<br>
                        Date: {exam.exam_date}
                    </div>
                </div>
            </div>
            
            <script>window.onload = function() {{ window.print(); }}</script>
        </body>
        </html>
        """
        return HttpResponse(html_content, content_type="text/html")

    @action(detail=True, methods=["get"])
    def print(self, request, pk=None):
        """Generate printable medical examination record HTML"""
        exam = self.get_object()

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Medical Examination - {exam.patient.get_full_name()}</title>
            <style>
                body {{ font-family: Arial, sans-serif; padding: 40px; max-width: 800px; margin: 0 auto; }}
                .header {{ text-align: center; border-bottom: 2px solid #0066cc; padding-bottom: 20px; margin-bottom: 30px; }}
                .header h1 {{ color: #0066cc; margin-bottom: 5px; }}
                .header p {{ color: #666; margin: 5px 0; }}
                .report-title {{ text-align: center; font-size: 20px; font-weight: bold; margin: 20px 0; }}
                .patient-info {{ background: #f5f5f5; padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
                .patient-info p {{ margin: 5px 0; }}
                .section {{ margin: 25px 0; }}
                .section h3 {{ color: #333; border-bottom: 1px solid #ddd; padding-bottom: 8px; }}
                .section-content {{ background: #fafafa; padding: 15px; border-radius: 8px; }}
                .vitals-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }}
                .vital-item {{ background: #e3f2fd; padding: 10px; border-radius: 5px; text-align: center; }}
                .vital-item label {{ display: block; font-size: 12px; color: #666; }}
                .vital-item span {{ font-weight: bold; font-size: 16px; }}
                .findings-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }}
                .finding-item {{ background: #fff; padding: 10px; border: 1px solid #ddd; border-radius: 5px; }}
                .finding-item label {{ display: block; font-weight: bold; font-size: 12px; color: #0066cc; margin-bottom: 5px; }}
                .conclusion {{ background: {'#d4edda' if exam.fit_for_purpose else '#f8d7da'}; 
                             padding: 20px; border-radius: 8px; margin: 20px 0; text-align: center; }}
                .conclusion h3 {{ color: {'#155724' if exam.fit_for_purpose else '#721c24'}; margin: 0; }}
                .signature {{ margin-top: 50px; }}
                .signature-line {{ border-top: 1px solid #000; width: 250px; margin-top: 50px; padding-top: 5px; }}
                @media print {{ body {{ padding: 20px; }} }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>WELLSPRING CLINIC</h1>
                <p>Medical Excellence & Compassionate Care</p>
                <p>Tel: +xxx-xxx-xxxx | Email: info@wellspringclinic.com</p>
            </div>
            
            <div class="report-title">MEDICAL EXAMINATION RECORD</div>
            
            <div class="patient-info">
                <p><strong>Patient Name:</strong> {exam.patient.get_full_name()}</p>
                <p><strong>Patient ID:</strong> {exam.patient.patient_number}</p>
                <p><strong>Date of Birth:</strong> {exam.patient.date_of_birth or 'N/A'}</p>
                <p><strong>Gender:</strong> {exam.patient.gender.title() if exam.patient.gender else 'N/A'}</p>
                <p><strong>Exam Date:</strong> {exam.exam_date}</p>
                <p><strong>Exam Type:</strong> {exam.get_exam_type_display()}</p>
                <p><strong>Requesting Organization:</strong> {exam.requesting_organization or 'N/A'}</p>
            </div>
            
            <div class="section">
                <h3>Vital Signs</h3>
                <div class="vitals-grid">
                    <div class="vital-item"><label>Blood Pressure</label><span>{exam.blood_pressure or 'N/A'}</span></div>
                    <div class="vital-item"><label>Pulse</label><span>{exam.pulse or 'N/A'} bpm</span></div>
                    <div class="vital-item"><label>Vision (Right)</label><span>{exam.vision_right or 'N/A'}</span></div>
                    <div class="vital-item"><label>Vision (Left)</label><span>{exam.vision_left or 'N/A'}</span></div>
                </div>
            </div>
            
            <div class="section">
                <h3>Physical Examination Findings</h3>
                <div class="findings-grid">
                    <div class="finding-item"><label>General Appearance</label>{exam.general_appearance or 'Not recorded'}</div>
                    <div class="finding-item"><label>Cardiovascular</label>{exam.cardiovascular or 'Not recorded'}</div>
                    <div class="finding-item"><label>Respiratory</label>{exam.respiratory or 'Not recorded'}</div>
                    <div class="finding-item"><label>Abdominal</label>{exam.abdominal or 'Not recorded'}</div>
                    <div class="finding-item"><label>Neurological</label>{exam.neurological or 'Not recorded'}</div>
                    <div class="finding-item"><label>Musculoskeletal</label>{exam.musculoskeletal or 'Not recorded'}</div>
                </div>
            </div>
            
            {'<div class="section"><h3>Disability</h3><div class="section-content">' + (exam.disability_details or 'Details not provided') + '</div></div>' if exam.any_disability else ''}
            
            {'<div class="section"><h3>Restrictions</h3><div class="section-content">' + exam.restrictions + '</div></div>' if exam.restrictions else ''}
            
            {'<div class="section"><h3>Additional Notes</h3><div class="section-content">' + exam.additional_notes + '</div></div>' if exam.additional_notes else ''}
            
            <div class="conclusion">
                <h3>{'✓ FIT FOR PURPOSE' if exam.fit_for_purpose else '✗ NOT FIT FOR PURPOSE'}</h3>
                <p>{exam.get_exam_type_display()}</p>
            </div>
            
            {'<p><strong>Certificate Number:</strong> ' + exam.certificate_number + '</p>' if exam.certificate_generated else ''}
            
            <div class="signature">
                <div class="signature-line">
                    Examining Doctor: {exam.examiner.get_full_name() if exam.examiner else 'N/A'}<br>
                    Date: {exam.exam_date}
                </div>
            </div>
            
            <script>window.onload = function() {{ window.print(); }}</script>
        </body>
        </html>
        """
        return HttpResponse(html_content, content_type="text/html")


class UltrasoundScanViewSet(viewsets.ModelViewSet):
    """
    API endpoint for ultrasound scans

    list: Get all ultrasound scans
    create: Create new scan
    retrieve: Get scan details
    update: Update scan
    partial_update: Partially update scan
    destroy: Delete scan
    by_patient: Get patient's ultrasound history
    obstetric_scans: Get all obstetric scans
    pending_reports: Get scans without reports
    """

    queryset = UltrasoundScan.objects.all()
    permission_classes = [CanViewPatientRecords, CanCreateServiceVisit]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["patient", "scan_type", "performed_by", "scan_date"]
    search_fields = ["patient__first_name", "patient__last_name", "indication"]
    ordering_fields = ["scan_date", "created_at"]
    ordering = ["-scan_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return UltrasoundScanListSerializer
        return UltrasoundScanSerializer

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get ultrasound scan statistics"""
        from datetime import timedelta

        today = timezone.now().date()
        start_of_week = today - timedelta(days=today.weekday())
        start_of_month = today.replace(day=1)

        return Response(
            {
                "total": self.queryset.count(),
                "obstetric": self.queryset.filter(scan_type="obstetric").count(),
                "week": self.queryset.filter(scan_date__gte=start_of_week).count(),
                "month": self.queryset.filter(scan_date__gte=start_of_month).count(),
            }
        )

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get ultrasound scans for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = UltrasoundScanSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = UltrasoundScanSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def obstetric_scans(self, request):
        """Get all obstetric (pregnancy) scans"""
        queryset = self.queryset.filter(scan_type="obstetric")

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = UltrasoundScanListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = UltrasoundScanListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def pending_reports(self, request):
        """Get scans without reports"""
        queryset = self.queryset.filter(report_generated=False)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = UltrasoundScanListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = UltrasoundScanListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def print(self, request, pk=None):
        """Generate printable ultrasound report HTML"""
        scan = self.get_object()

        gestational_info = ""
        if scan.scan_type == "obstetric" and scan.gestational_age_weeks:
            gestational_info = f"""
            <div class="highlight-box" style="background: #fce4ec; border-left: 4px solid #e91e63; padding: 15px; margin: 20px 0;">
                <h4 style="color: #c2185b; margin: 0 0 10px 0;">Gestational Age</h4>
                <p style="font-size: 24px; font-weight: bold; color: #880e4f; margin: 0;">
                    {scan.gestational_age_weeks} weeks {scan.gestational_age_days or 0} days
                </p>
            </div>
            """

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Ultrasound Report - {scan.patient.get_full_name()}</title>
            <style>
                body {{ font-family: Arial, sans-serif; padding: 40px; max-width: 800px; margin: 0 auto; }}
                .header {{ text-align: center; border-bottom: 2px solid #9c27b0; padding-bottom: 20px; margin-bottom: 30px; }}
                .header h1 {{ color: #9c27b0; margin-bottom: 5px; }}
                .header p {{ color: #666; margin: 5px 0; }}
                .report-title {{ text-align: center; font-size: 20px; font-weight: bold; margin: 20px 0; color: #9c27b0; }}
                .patient-info {{ background: #f5f5f5; padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
                .patient-info p {{ margin: 5px 0; }}
                .section {{ margin: 25px 0; }}
                .section h3 {{ color: #333; border-bottom: 1px solid #ddd; padding-bottom: 8px; }}
                .section-content {{ background: #fafafa; padding: 15px; border-radius: 8px; white-space: pre-wrap; }}
                .impression {{ background: #ede7f6; border-left: 4px solid #9c27b0; padding: 15px; }}
                .signature {{ margin-top: 50px; }}
                .signature-line {{ border-top: 1px solid #000; width: 250px; margin-top: 50px; padding-top: 5px; }}
                @media print {{ body {{ padding: 20px; }} }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>WELLSPRING CLINIC</h1>
                <p>Medical Excellence & Compassionate Care</p>
                <p>Tel: +xxx-xxx-xxxx | Email: info@wellspringclinic.com</p>
            </div>
            
            <div class="report-title">ULTRASOUND SCAN REPORT - {scan.get_scan_type_display().upper()}</div>
            
            <div class="patient-info">
                <p><strong>Patient Name:</strong> {scan.patient.get_full_name()}</p>
                <p><strong>Patient ID:</strong> {scan.patient.patient_id}</p>
                <p><strong>Date of Birth:</strong> {scan.patient.date_of_birth or 'N/A'}</p>
                <p><strong>Scan Date:</strong> {scan.scan_date}</p>
            </div>
            
            {gestational_info}
            
            <div class="section">
                <h3>Indication</h3>
                <div class="section-content">{scan.indication or 'Not specified'}</div>
            </div>
            
            <div class="section">
                <h3>Findings</h3>
                <div class="section-content">{scan.findings or 'No findings recorded'}</div>
            </div>
            
            <div class="section">
                <h3>Impression</h3>
                <div class="section-content impression">{scan.impression or 'No impression recorded'}</div>
            </div>
            
            <div class="signature">
                <div class="signature-line">
                    Sonographer: {scan.performed_by.get_full_name() if scan.performed_by else 'N/A'}<br>
                    Date: {scan.scan_date}
                </div>
            </div>
            
            <p style="font-size: 12px; color: #666; margin-top: 30px; text-align: center;">
                This report should be correlated with clinical findings.
            </p>
            
            <script>window.onload = function() {{ window.print(); }}</script>
        </body>
        </html>
        """
        return HttpResponse(html_content, content_type="text/html")


class WoundCareViewSet(viewsets.ModelViewSet):
    """
    API endpoint for wound care records

    list: Get all wound care records
    create: Create new wound care record
    retrieve: Get wound care details
    update: Update wound care record
    partial_update: Partially update wound care record
    destroy: Delete wound care record
    by_patient: Get patient's wound care history
    active_wounds: Get wounds that are not healed
    due_for_dressing: Get wounds due for next dressing
    """

    queryset = WoundCare.objects.all()
    permission_classes = [CanViewPatientRecords, CanCreateServiceVisit]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = [
        "patient",
        "wound_type",
        "healing_status",
        "performed_by",
        "assessment_date",
    ]
    search_fields = ["patient__first_name", "patient__last_name", "wound_location"]
    ordering_fields = ["assessment_date", "next_dressing_date", "created_at"]
    ordering = ["-assessment_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return WoundCareListSerializer
        return WoundCareSerializer

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get wound care statistics"""
        today = timezone.now().date()
        start_of_month = today.replace(day=1)
        return Response(
            {
                "total": self.queryset.count(),
                "improving": self.queryset.filter(healing_status="improving").count(),
                "healed": self.queryset.filter(healing_status="healed").count(),
                "needs_followup": self.queryset.filter(
                    healing_status__in=["deteriorating", "no_change"]
                ).count(),
                "month": self.queryset.filter(
                    assessment_date__gte=start_of_month
                ).count(),
            }
        )

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get wound care history for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = WoundCareSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = WoundCareSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def active_wounds(self, request):
        """Get wounds that are not healed"""
        queryset = self.queryset.exclude(healing_status="healed")

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = WoundCareListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = WoundCareListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def due_for_dressing(self, request):
        """Get wounds due for next dressing"""
        today = timezone.now().date()
        queryset = self.queryset.filter(
            next_dressing_date__lte=today,
            healing_status__in=["deteriorating", "no_change", "improving"],
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = WoundCareListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = WoundCareListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def print(self, request, pk=None):
        """Generate printable wound care record HTML"""
        wound = self.get_object()

        status_colors = {
            "deteriorating": ("#f8d7da", "#721c24"),
            "no_change": ("#e2e3e5", "#383d41"),
            "improving": ("#d4edda", "#155724"),
            "healed": ("#cce5ff", "#004085"),
        }
        bg_color, text_color = status_colors.get(
            wound.healing_status, ("#e2e3e5", "#383d41")
        )

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Wound Care Record - {wound.patient.get_full_name()}</title>
            <style>
                body {{ font-family: Arial, sans-serif; padding: 40px; max-width: 800px; margin: 0 auto; }}
                .header {{ text-align: center; border-bottom: 2px solid #ff9800; padding-bottom: 20px; margin-bottom: 30px; }}
                .header h1 {{ color: #ff9800; margin-bottom: 5px; }}
                .header p {{ color: #666; margin: 5px 0; }}
                .report-title {{ text-align: center; font-size: 20px; font-weight: bold; margin: 20px 0; }}
                .patient-info {{ background: #f5f5f5; padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
                .patient-info p {{ margin: 5px 0; }}
                .section {{ margin: 25px 0; }}
                .section h3 {{ color: #333; border-bottom: 1px solid #ddd; padding-bottom: 8px; }}
                .section-content {{ background: #fafafa; padding: 15px; border-radius: 8px; }}
                .wound-details {{ display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }}
                .wound-details .item {{ background: #fff3e0; padding: 10px; border-radius: 5px; }}
                .wound-details .item label {{ font-weight: bold; display: block; color: #e65100; font-size: 12px; }}
                .status-box {{ background: {bg_color}; color: {text_color}; padding: 20px; text-align: center; border-radius: 8px; margin: 20px 0; }}
                .status-box h3 {{ margin: 0; text-transform: uppercase; }}
                .treatment {{ background: #e8f5e9; border-left: 4px solid #4caf50; padding: 15px; }}
                .signature {{ margin-top: 50px; }}
                .signature-line {{ border-top: 1px solid #000; width: 250px; margin-top: 50px; padding-top: 5px; }}
                @media print {{ body {{ padding: 20px; }} }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>WELLSPRING CLINIC</h1>
                <p>Medical Excellence & Compassionate Care</p>
                <p>Tel: +xxx-xxx-xxxx | Email: info@wellspringclinic.com</p>
            </div>
            
            <div class="report-title">WOUND CARE ASSESSMENT RECORD</div>
            
            <div class="patient-info">
                <p><strong>Patient Name:</strong> {wound.patient.get_full_name()}</p>
                <p><strong>Patient ID:</strong> {wound.patient.patient_id}</p>
                <p><strong>Assessment Date:</strong> {wound.assessment_date}</p>
            </div>
            
            <div class="section">
                <h3>Wound Details</h3>
                <div class="wound-details">
                    <div class="item"><label>Location</label> {wound.wound_location}</div>
                    <div class="item"><label>Type</label> {wound.get_wound_type_display()}</div>
                    <div class="item"><label>Date of Injury</label> {wound.wound_date}</div>
                    <div class="item"><label>Size (L × W × D)</label> {wound.wound_size_length} × {wound.wound_size_width}{f' × {wound.wound_size_depth}' if wound.wound_size_depth else ''} cm</div>
                    <div class="item"><label>Exudate Type</label> {wound.exudate_type or 'N/A'}</div>
                    <div class="item"><label>Exudate Amount</label> {wound.exudate_amount or 'N/A'}</div>
                    <div class="item"><label>Pain Level</label> {wound.pain_level}/10 if wound.pain_level else 'N/A'</div>
                    <div class="item"><label>Dressing Type</label> {wound.dressing_type or 'N/A'}</div>
                </div>
            </div>
            
            <div class="section">
                <h3>Wound Appearance</h3>
                <div class="section-content">{wound.wound_appearance or 'Not recorded'}</div>
            </div>
            
            <div class="section">
                <h3>Treatment Performed</h3>
                <div class="section-content treatment">{wound.treatment_performed or 'Not recorded'}</div>
            </div>
            
            <div class="status-box">
                <h3>Healing Status: {wound.get_healing_status_display() if wound.healing_status else 'Not Assessed'}</h3>
            </div>
            
            {'<div class="section"><h3>Next Dressing Date</h3><p style="font-size: 18px; font-weight: bold;">' + str(wound.next_dressing_date) + '</p></div>' if wound.next_dressing_date else ''}
            
            <div class="signature">
                <div class="signature-line">
                    Healthcare Provider: {wound.performed_by.get_full_name() if wound.performed_by else 'N/A'}<br>
                    Date: {wound.assessment_date}
                </div>
            </div>
            
            <script>window.onload = function() {{ window.print(); }}</script>
        </body>
        </html>
        """
        return HttpResponse(html_content, content_type="text/html")


class FamilyPlanningViewSet(viewsets.ModelViewSet):
    """
    API endpoint for family planning records

    list: Get all family planning records
    create: Create new record
    retrieve: Get record details
    update: Update record
    partial_update: Partially update record
    destroy: Delete record
    by_patient: Get patient's family planning history
    by_method: Get records by method type
    due_for_review: Get patients due for follow-up
    """

    queryset = FamilyPlanning.objects.all()
    permission_classes = [CanViewPatientRecords, CanCreateServiceVisit]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["patient", "method", "performed_by", "visit_date"]
    search_fields = ["patient__first_name", "patient__last_name"]
    ordering_fields = ["visit_date", "next_appointment_date", "created_at"]
    ordering = ["-visit_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return FamilyPlanningListSerializer
        return FamilyPlanningSerializer

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get family planning statistics"""
        today = timezone.now().date()
        start_of_month = today.replace(day=1)
        return Response(
            {
                "total": self.queryset.values("patient").distinct().count(),
                "iud": self.queryset.filter(method="iud").count(),
                "injection": self.queryset.filter(method="injection").count(),
                "followups_due": self.queryset.filter(
                    next_appointment_date__lte=today
                ).count(),
                "month": self.queryset.filter(visit_date__gte=start_of_month).count(),
            }
        )

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get family planning history for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = FamilyPlanningSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = FamilyPlanningSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def by_method(self, request):
        """Get statistics by method type"""
        method_stats = {}

        for method_code, method_name in FamilyPlanning.METHOD_CHOICES:
            count = self.queryset.filter(method=method_code).count()
            method_stats[method_code] = {"method_name": method_name, "count": count}

        return Response(method_stats)

    @action(detail=False, methods=["get"])
    def due_for_review(self, request):
        """Get patients due for follow-up appointment"""
        today = timezone.now().date()
        queryset = self.queryset.filter(next_appointment_date__lte=today)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = FamilyPlanningListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = FamilyPlanningListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def print(self, request, pk=None):
        """Generate printable family planning record HTML"""
        fp = self.get_object()

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Family Planning Record - {fp.patient.get_full_name()}</title>
            <style>
                body {{ font-family: Arial, sans-serif; padding: 40px; max-width: 800px; margin: 0 auto; }}
                .header {{ text-align: center; border-bottom: 2px solid #4caf50; padding-bottom: 20px; margin-bottom: 30px; }}
                .header h1 {{ color: #4caf50; margin-bottom: 5px; }}
                .header p {{ color: #666; margin: 5px 0; }}
                .report-title {{ text-align: center; font-size: 20px; font-weight: bold; margin: 20px 0; }}
                .patient-info {{ background: #f5f5f5; padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
                .patient-info p {{ margin: 5px 0; }}
                .section {{ margin: 25px 0; }}
                .section h3 {{ color: #333; border-bottom: 1px solid #ddd; padding-bottom: 8px; }}
                .section-content {{ background: #fafafa; padding: 15px; border-radius: 8px; }}
                .method-box {{ background: #e8f5e9; border-left: 4px solid #4caf50; padding: 20px; text-align: center; margin: 20px 0; }}
                .method-box h3 {{ color: #2e7d32; margin: 0 0 10px 0; }}
                .method-box p {{ margin: 5px 0; color: #388e3c; }}
                .vitals {{ display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }}
                .vitals .item {{ background: #fff; padding: 15px; border: 1px solid #ddd; border-radius: 8px; text-align: center; }}
                .vitals .item label {{ display: block; color: #666; font-size: 12px; }}
                .vitals .item span {{ font-size: 24px; font-weight: bold; color: #333; }}
                .signature {{ margin-top: 50px; }}
                .signature-line {{ border-top: 1px solid #000; width: 250px; margin-top: 50px; padding-top: 5px; }}
                @media print {{ body {{ padding: 20px; }} }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>WELLSPRING CLINIC</h1>
                <p>Medical Excellence & Compassionate Care</p>
                <p>Tel: +xxx-xxx-xxxx | Email: info@wellspringclinic.com</p>
            </div>
            
            <div class="report-title">FAMILY PLANNING RECORD</div>
            
            <div class="patient-info">
                <p><strong>Patient Name:</strong> {fp.patient.get_full_name()}</p>
                <p><strong>Patient ID:</strong> {fp.patient.patient_id}</p>
                <p><strong>Visit Date:</strong> {fp.visit_date}</p>
            </div>
            
            <div class="method-box">
                <h3>Contraception Method</h3>
                <p style="font-size: 24px; font-weight: bold;">{fp.get_method_display()}</p>
                <p>Started: {fp.method_start_date}</p>
                {'<p>Next Appointment: ' + str(fp.next_appointment_date) + '</p>' if fp.next_appointment_date else ''}
            </div>
            
            <div class="section">
                <h3>Vital Signs</h3>
                <div class="vitals">
                    <div class="item">
                        <label>Blood Pressure</label>
                        <span>{fp.blood_pressure or 'N/A'}</span>
                    </div>
                    <div class="item">
                        <label>Weight</label>
                        <span>{str(fp.weight) + ' kg' if fp.weight else 'N/A'}</span>
                    </div>
                </div>
            </div>
            
            <div class="section">
                <h3>Counseling Provided</h3>
                <div class="section-content">{fp.counseling_provided or 'No notes recorded'}</div>
                <p style="margin-top: 10px;">
                    <strong>Side Effects Discussed:</strong> {'Yes' if fp.side_effects_discussed else 'No'}
                </p>
            </div>
            
            {'<div class="section"><h3>Side Effects Experienced</h3><div class="section-content" style="background: #fff3e0; border-left: 4px solid #ff9800;">' + fp.side_effects_experienced + '</div></div>' if fp.side_effects_experienced else ''}
            
            {'<div class="section"><h3>Additional Notes</h3><div class="section-content">' + fp.additional_notes + '</div></div>' if fp.additional_notes else ''}
            
            <div class="signature">
                <div class="signature-line">
                    Healthcare Provider: {fp.performed_by.get_full_name() if fp.performed_by else 'N/A'}<br>
                    Date: {fp.visit_date}
                </div>
            </div>
            
            <p style="font-size: 12px; color: #666; margin-top: 30px; text-align: center;">
                This document is confidential. For medical use only.
            </p>
            
            <script>window.onload = function() {{ window.print(); }}</script>
        </body>
        </html>
        """
        return HttpResponse(html_content, content_type="text/html")
