"""
Tests for patient models, views, and serializers.
"""
import pytest
from django.utils import timezone
from rest_framework import status

from tests.factories import PatientFactory, UserFactory


@pytest.mark.django_db
class TestPatientModel:
    """Tests for the Patient model."""

    def test_create_patient(self):
        patient = PatientFactory(first_name="John", last_name="Doe")
        assert patient.patient_id is not None
        assert patient.patient_number is not None
        assert patient.patient_number.startswith("WS-")
        assert patient.status == "active"

    def test_auto_generated_patient_number_format(self):
        patient = PatientFactory()
        today = timezone.now().date().strftime("%Y%m%d")
        assert patient.patient_number.startswith(f"WS-{today}-")

    def test_sequential_patient_numbers(self):
        p1 = PatientFactory()
        p2 = PatientFactory()
        num1 = int(p1.patient_number.split("-")[-1])
        num2 = int(p2.patient_number.split("-")[-1])
        assert num2 == num1 + 1

    def test_full_name_without_middle(self):
        patient = PatientFactory(first_name="John", middle_name="", last_name="Doe")
        assert patient.get_full_name() == "John Doe"

    def test_full_name_with_middle(self):
        patient = PatientFactory(
            first_name="John", middle_name="Michael", last_name="Doe"
        )
        assert patient.get_full_name() == "John Michael Doe"

    def test_age_calculation(self):
        dob = timezone.now().date() - timezone.timedelta(days=365 * 30)
        patient = PatientFactory(date_of_birth=dob)
        assert patient.get_age() in (29, 30)  # Edge case around birthday

    def test_chronic_conditions_display_empty(self):
        patient = PatientFactory(chronic_conditions=[])
        assert patient.get_chronic_conditions_display() == "None"

    def test_chronic_conditions_display_with_items(self):
        patient = PatientFactory(
            chronic_conditions=["hypertension", "diabetes"]
        )
        assert patient.get_chronic_conditions_display() == "hypertension, diabetes"

    def test_has_medical_aid_true(self):
        patient = PatientFactory(
            medical_aid_provider="CIMAS", medical_aid_number="123456"
        )
        assert patient.has_medical_aid() is True

    def test_has_medical_aid_false(self):
        patient = PatientFactory(medical_aid_provider="", medical_aid_number="")
        assert patient.has_medical_aid() is False

    def test_string_representation(self):
        patient = PatientFactory(first_name="Jane", last_name="Smith")
        s = str(patient)
        assert "Jane Smith" in s
        assert patient.patient_number in s


@pytest.mark.django_db
class TestPatientAPI:
    """Tests for patient CRUD via API."""

    LIST_URL = "/api/patients/patients/"

    def test_list_patients_as_doctor(self, doctor_client, patient):
        resp = doctor_client.get(self.LIST_URL)
        assert resp.status_code == status.HTTP_200_OK
        # Handle both paginated (dict) and non-paginated (list) responses
        if isinstance(resp.data, dict):
            assert resp.data["count"] >= 1
        else:
            assert len(resp.data) >= 1

    def test_list_patients_unauthenticated(self, api_client):
        resp = api_client.get(self.LIST_URL)
        assert resp.status_code in (
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        )

    def test_create_patient(self, doctor_client, doctor_user):
        data = {
            "first_name": "New",
            "last_name": "Patient",
            "date_of_birth": "1990-01-15",
            "gender": "M",
            "phone_primary": "+263771234567",
            "physical_address": "123 Main St",
            "city": "Harare",
            "emergency_contact_name": "Emergency Person",
            "emergency_contact_phone": "+263771234568",
        }
        resp = doctor_client.post(self.LIST_URL, data, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["first_name"] == "New"

    def test_retrieve_patient(self, doctor_client, patient):
        resp = doctor_client.get(f"{self.LIST_URL}{patient.patient_id}/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["patient_id"] == str(patient.patient_id)

    def test_update_patient(self, doctor_client, patient):
        resp = doctor_client.patch(
            f"{self.LIST_URL}{patient.patient_id}/",
            {"city": "Bulawayo"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK

    def test_delete_patient_soft_deletes(self, doctor_client, patient):
        resp = doctor_client.delete(f"{self.LIST_URL}{patient.patient_id}/")
        assert resp.status_code in (status.HTTP_200_OK, status.HTTP_204_NO_CONTENT)
        patient.refresh_from_db()
        assert patient.status == "inactive"

    def test_chronic_patients_endpoint(self, doctor_client):
        PatientFactory(is_chronic_patient=True, status="active")
        PatientFactory(is_chronic_patient=False, status="active")
        resp = doctor_client.get(f"{self.LIST_URL}chronic_patients/")
        assert resp.status_code == status.HTTP_200_OK

    def test_stats_endpoint(self, doctor_client, patient):
        resp = doctor_client.get(f"{self.LIST_URL}stats/")
        assert resp.status_code == status.HTTP_200_OK
        assert "total" in resp.data
        assert "active" in resp.data
        assert "chronic" in resp.data

    def test_summary_endpoint(self, doctor_client, patient):
        resp = doctor_client.get(f"{self.LIST_URL}{patient.patient_id}/summary/")
        assert resp.status_code == status.HTTP_200_OK
        assert "patient" in resp.data
        assert "total_appointments" in resp.data

    def test_search_by_name(self, doctor_client):
        PatientFactory(first_name="Unique", last_name="Searchable")
        resp = doctor_client.get(f"{self.LIST_URL}?search=Unique")
        assert resp.status_code == status.HTTP_200_OK

    def test_filter_by_status(self, doctor_client, patient):
        resp = doctor_client.get(f"{self.LIST_URL}?status=active")
        assert resp.status_code == status.HTTP_200_OK
