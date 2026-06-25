"""
Tests for the critical-fix PHI protections:
  - C2: persistent DB audit trail for patient/EMR access (including views)
  - C3: authenticated-only download of PHI files (documents, lab results)
"""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APIClient

from tests.factories import LabTestFactory


@pytest.mark.django_db
class TestPHIAuditTrail:
    """C2 — every access to a patient record is recorded to AuditLog."""

    def test_patient_view_creates_audit_log(self, doctor_user, patient):
        from apps.accounts.models import AuditLog

        # Session auth (the way clinic staff actually use the app) so the
        # AuditLoggingMiddleware can resolve request.user.
        client = APIClient()
        assert client.login(username=doctor_user.username, password="TestPass123!")

        resp = client.get(f"/api/patients/patients/{patient.patient_id}/")
        assert resp.status_code == status.HTTP_200_OK

        log = AuditLog.objects.filter(
            user=doctor_user, action="view", resource_type="patients/patients"
        ).first()
        assert log is not None
        assert log.resource_id == str(patient.patient_id)
        assert log.ip_address is not None

    def test_patient_create_is_audited_as_create(self, doctor_user):
        from apps.accounts.models import AuditLog

        client = APIClient()
        client.login(username=doctor_user.username, password="TestPass123!")
        payload = {
            "first_name": "Jane",
            "last_name": "Doe",
            "date_of_birth": "1990-01-01",
            "gender": "F",
            "phone_primary": "+263771234567",
            "physical_address": "1 Main St",
            "emergency_contact_name": "John Doe",
            "emergency_contact_phone": "+263771234568",
        }
        resp = client.post("/api/patients/patients/", payload, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        assert AuditLog.objects.filter(user=doctor_user, action="create").exists()


@pytest.mark.django_db
class TestProtectedFileDownload:
    """C3 — PHI files are only reachable through authenticated, audited views."""

    def _make_document(self, patient):
        from apps.patients.models import PatientDocument

        return PatientDocument.objects.create(
            patient=patient,
            document_type="other",
            title="Confidential Scan",
            file=SimpleUploadedFile(
                "scan.txt", b"secret-phi-content", content_type="text/plain"
            ),
        )

    def test_document_download_denied_when_unauthenticated(
        self, patient, settings, tmp_path
    ):
        settings.MEDIA_ROOT = str(tmp_path)
        doc = self._make_document(patient)
        resp = APIClient().get(f"/api/patients/documents/{doc.document_id}/download/")
        assert resp.status_code in (
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        )

    def test_document_download_allowed_for_clinical_role(
        self, doctor_client, patient, settings, tmp_path
    ):
        settings.MEDIA_ROOT = str(tmp_path)
        doc = self._make_document(patient)
        resp = doctor_client.get(f"/api/patients/documents/{doc.document_id}/download/")
        assert resp.status_code == status.HTTP_200_OK
        body = b"".join(resp.streaming_content)
        assert b"secret-phi-content" in body

    def test_document_serializer_hides_raw_media_path(
        self, doctor_client, patient, settings, tmp_path
    ):
        settings.MEDIA_ROOT = str(tmp_path)
        doc = self._make_document(patient)
        resp = doctor_client.get(f"/api/patients/documents/{doc.document_id}/")
        assert resp.status_code == status.HTTP_200_OK
        # Raw file path is not exposed; a protected download URL is.
        assert "file" not in resp.data
        assert "download_url" in resp.data
        assert str(doc.document_id) in resp.data["download_url"]

    def test_lab_result_download_allowed_for_clinical_role(
        self, doctor_client, settings, tmp_path
    ):
        settings.MEDIA_ROOT = str(tmp_path)
        lab = LabTestFactory(
            results_file=SimpleUploadedFile(
                "result.txt", b"lab-phi", content_type="text/plain"
            )
        )
        resp = doctor_client.get(f"/api/emr/lab-tests/{lab.test_id}/download_results/")
        assert resp.status_code == status.HTTP_200_OK
        assert b"lab-phi" in b"".join(resp.streaming_content)


@pytest.mark.django_db
class TestReceptionistScope:
    """H1 + RBAC split: receptionists are front-desk (demographics + billing),
    but must NOT reach clinical EMR; clinical staff must NOT manage billing."""

    def test_receptionist_can_view_patient_demographics(
        self, receptionist_client, patient
    ):
        resp = receptionist_client.get("/api/patients/patients/")
        assert resp.status_code == status.HTTP_200_OK

    def test_receptionist_can_register_patient(self, receptionist_client):
        payload = {
            "first_name": "Reg",
            "last_name": "Desk",
            "date_of_birth": "1985-05-05",
            "gender": "M",
            "phone_primary": "+263771234567",
            "physical_address": "2 Desk Rd",
            "emergency_contact_name": "Kin",
            "emergency_contact_phone": "+263771234568",
        }
        resp = receptionist_client.post(
            "/api/patients/patients/", payload, format="json"
        )
        assert resp.status_code == status.HTTP_201_CREATED

    def test_receptionist_denied_clinical_emr(self, receptionist_client):
        # Visits expose diagnoses / SOAP notes — front desk must not see them.
        resp = receptionist_client.get("/api/emr/visits/")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_doctor_allowed_clinical_emr(self, doctor_client):
        resp = doctor_client.get("/api/emr/visits/")
        assert resp.status_code == status.HTTP_200_OK

    def test_receptionist_can_manage_billing(self, receptionist_client):
        # Permission must pass (not 403); payload is intentionally minimal so a 400 is fine.
        resp = receptionist_client.post("/api/billing/bills/", {}, format="json")
        assert resp.status_code != status.HTTP_403_FORBIDDEN

    def test_doctor_cannot_manage_billing(self, doctor_client):
        resp = doctor_client.post("/api/billing/bills/", {}, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_everyone_can_view_bills(self, doctor_client):
        resp = doctor_client.get("/api/billing/bills/")
        assert resp.status_code == status.HTTP_200_OK
