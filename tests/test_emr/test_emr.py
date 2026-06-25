"""
Tests for EMR models and views — visits, prescriptions, lab tests.
"""

import pytest
from django.utils import timezone
from rest_framework import status

from tests.factories import (ChronicMonitoringFactory, LabTestFactory,
                             PatientFactory, PrescriptionFactory,
                             PrescriptionItemFactory, VisitFactory)


@pytest.mark.django_db
class TestVisitModel:
    """Tests for the Visit model."""

    def test_create_visit(self):
        visit = VisitFactory(chief_complaint="Headache", diagnosis="Migraine")
        assert visit.visit_id is not None
        assert visit.status == "in_progress"

    def test_bmi_auto_calculation(self):
        visit = VisitFactory(vital_signs={"weight": 70, "height": 175})
        visit.save()
        assert visit.vital_signs.get("bmi") is not None
        expected_bmi = round(70 / (1.75**2), 1)
        assert visit.vital_signs["bmi"] == expected_bmi

    def test_bmi_not_calculated_without_data(self):
        visit = VisitFactory(vital_signs={})
        visit.save()
        assert visit.get_bmi() is None

    def test_string_representation(self):
        visit = VisitFactory()
        s = str(visit)
        assert str(visit.visit_date) in s


@pytest.mark.django_db
class TestVisitAPI:
    """Tests for the Visit API endpoints."""

    LIST_URL = "/api/emr/visits/"

    def test_list_visits(self, doctor_client, visit):
        resp = doctor_client.get(self.LIST_URL)
        assert resp.status_code == status.HTTP_200_OK

    def test_create_visit(self, doctor_client, patient):
        data = {
            "patient": str(patient.patient_id),
            "visit_date": str(timezone.now().date()),
            "visit_time": "10:00:00",
            "visit_type": "consultation",
            "chief_complaint": "Chest pain",
            "diagnosis": "Possible angina",
        }
        resp = doctor_client.post(self.LIST_URL, data, format="json")
        assert resp.status_code == status.HTTP_201_CREATED

    def test_today_visits(self, doctor_client, visit):
        resp = doctor_client.get(f"{self.LIST_URL}today/")
        assert resp.status_code == status.HTTP_200_OK

    def test_complete_visit(self, doctor_client, visit):
        resp = doctor_client.post(f"{self.LIST_URL}{visit.visit_id}/complete_visit/")
        assert resp.status_code == status.HTTP_200_OK
        visit.refresh_from_db()
        assert visit.status == "completed"

    def test_visit_stats(self, doctor_client, visit):
        resp = doctor_client.get(f"{self.LIST_URL}stats/")
        assert resp.status_code == status.HTTP_200_OK
        assert "today" in resp.data
        assert "by_type" in resp.data


@pytest.mark.django_db
class TestPrescriptionModel:
    """Tests for the Prescription model."""

    def test_create_prescription(self):
        rx = PrescriptionFactory()
        assert rx.prescription_id is not None
        assert rx.status == "pending"

    def test_prescription_item_fully_dispensed(self):
        item = PrescriptionItemFactory(quantity_prescribed=10, quantity_dispensed=10)
        assert item.is_fully_dispensed() is True

    def test_prescription_item_not_fully_dispensed(self):
        item = PrescriptionItemFactory(quantity_prescribed=10, quantity_dispensed=5)
        assert item.is_fully_dispensed() is False


@pytest.mark.django_db
class TestPrescriptionAPI:
    """Tests for the Prescription API endpoints."""

    LIST_URL = "/api/emr/prescriptions/"

    def test_list_prescriptions(self, doctor_client, prescription):
        resp = doctor_client.get(self.LIST_URL)
        assert resp.status_code == status.HTTP_200_OK

    def test_pending_prescriptions(self, doctor_client, prescription):
        resp = doctor_client.get(f"{self.LIST_URL}pending/")
        assert resp.status_code == status.HTTP_200_OK

    def test_dispense_prescription(self, pharmacist_client, prescription):
        resp = pharmacist_client.post(
            f"{self.LIST_URL}{prescription.prescription_id}/dispense/"
        )
        assert resp.status_code == status.HTTP_200_OK
        prescription.refresh_from_db()
        assert prescription.status == "dispensed"

    def test_dispense_already_dispensed(self, pharmacist_client, prescription):
        prescription.status = "dispensed"
        prescription.save()
        resp = pharmacist_client.post(
            f"{self.LIST_URL}{prescription.prescription_id}/dispense/"
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_partially_dispense(self, pharmacist_client, prescription):
        item = prescription.items.first()
        resp = pharmacist_client.post(
            f"{self.LIST_URL}{prescription.prescription_id}/partially_dispense/",
            {"items": [{"item_id": item.item_id, "quantity": 5}]},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        prescription.refresh_from_db()
        assert prescription.status == "partially_dispensed"


@pytest.mark.django_db
class TestLabTestAPI:
    """Tests for the Lab Test API endpoints."""

    LIST_URL = "/api/emr/lab-tests/"

    def test_list_lab_tests(self, doctor_client):
        LabTestFactory()
        resp = doctor_client.get(self.LIST_URL)
        assert resp.status_code == status.HTTP_200_OK

    def test_add_results(self, doctor_client):
        lab = LabTestFactory()
        resp = doctor_client.post(
            f"{self.LIST_URL}{lab.test_id}/add_results/",
            {"results": "Normal", "status": "results_received"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        lab.refresh_from_db()
        assert lab.status == "results_received"

    def test_pending_lab_tests(self, doctor_client):
        LabTestFactory(status="ordered")
        resp = doctor_client.get(f"{self.LIST_URL}pending/")
        assert resp.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestChronicMonitoringAPI:
    """Tests for Chronic Monitoring endpoints."""

    LIST_URL = "/api/emr/chronic-monitoring/"

    def test_list_chronic_monitoring(self, doctor_client):
        ChronicMonitoringFactory()
        resp = doctor_client.get(self.LIST_URL)
        assert resp.status_code == status.HTTP_200_OK

    def test_overdue_reviews(self, doctor_client):
        patient = PatientFactory(is_chronic_patient=True)
        visit = VisitFactory(patient=patient)
        ChronicMonitoringFactory(
            patient=patient,
            visit=visit,
            next_review_date=timezone.now().date() - timezone.timedelta(days=30),
        )
        resp = doctor_client.get(f"{self.LIST_URL}overdue_reviews/")
        assert resp.status_code == status.HTTP_200_OK

    def test_trends(self, doctor_client):
        patient = PatientFactory(is_chronic_patient=True)
        visit = VisitFactory(patient=patient)
        ChronicMonitoringFactory(
            patient=patient, visit=visit, bp_systolic=140, bp_diastolic=90
        )
        resp = doctor_client.get(
            f"{self.LIST_URL}trends/?patient_id={patient.patient_id}"
        )
        assert resp.status_code == status.HTTP_200_OK
        assert "bp_trends" in resp.data
