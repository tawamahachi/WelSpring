"""
Tests for billing models and views — bills, payments, medical aid claims.
"""

from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework import status

from tests.factories import PatientFactory, UserFactory


@pytest.mark.django_db
class TestBillModel:
    """Tests for the Bill model."""

    def test_auto_bill_number(self):
        from apps.billing.models import Bill

        patient = PatientFactory()
        bill = Bill.objects.create(
            patient=patient,
            subtotal=Decimal("100.00"),
            created_by=UserFactory(receptionist=True),
        )
        assert bill.bill_number is not None
        assert bill.bill_number.startswith("INV-")

    def test_total_amount_calculation(self):
        from apps.billing.models import Bill

        patient = PatientFactory()
        bill = Bill.objects.create(
            patient=patient,
            subtotal=Decimal("100.00"),
            tax_amount=Decimal("15.00"),
            discount_amount=Decimal("10.00"),
            created_by=UserFactory(receptionist=True),
        )
        assert bill.total_amount == Decimal("105.00")  # 100 + 15 - 10

    def test_amount_outstanding_equals_total_initially(self):
        from apps.billing.models import Bill

        patient = PatientFactory()
        bill = Bill.objects.create(
            patient=patient,
            subtotal=Decimal("200.00"),
            created_by=UserFactory(receptionist=True),
        )
        assert bill.amount_outstanding == bill.total_amount

    def test_status_defaults_to_pending(self):
        from apps.billing.models import Bill

        patient = PatientFactory()
        bill = Bill.objects.create(
            patient=patient,
            subtotal=Decimal("100.00"),
            created_by=UserFactory(receptionist=True),
        )
        assert bill.status == "pending"


@pytest.mark.django_db
class TestPaymentModel:
    """Tests for the Payment model."""

    def test_create_payment(self):
        from apps.billing.models import Bill, Payment

        patient = PatientFactory()
        bill = Bill.objects.create(
            patient=patient,
            subtotal=Decimal("100.00"),
            created_by=UserFactory(receptionist=True),
        )

        payment = Payment.objects.create(
            bill=bill,
            patient=patient,
            amount=Decimal("50.00"),
            payment_method="cash",
            transaction_status="successful",
        )
        assert payment.payment_id is not None
        assert payment.amount == Decimal("50.00")


@pytest.mark.django_db
class TestBillAPI:
    """Tests for the Bill API endpoints."""

    LIST_URL = "/api/billing/bills/"

    def test_list_bills(self, doctor_client):
        resp = doctor_client.get(self.LIST_URL)
        assert resp.status_code == status.HTTP_200_OK

    def test_stats_endpoint(self, doctor_client):
        resp = doctor_client.get(f"{self.LIST_URL}stats/")
        assert resp.status_code == status.HTTP_200_OK
        assert "total" in resp.data
        assert "total_paid" in resp.data
        assert "outstanding" in resp.data
        assert "overdue" in resp.data

    def test_pending_bills(self, doctor_client):
        resp = doctor_client.get(f"{self.LIST_URL}pending/")
        assert resp.status_code == status.HTTP_200_OK

    def test_overdue_bills(self, doctor_client):
        resp = doctor_client.get(f"{self.LIST_URL}overdue/")
        assert resp.status_code == status.HTTP_200_OK

    def test_cancel_bill(self, receptionist_client):
        from apps.billing.models import Bill

        patient = PatientFactory()
        bill = Bill.objects.create(
            patient=patient,
            subtotal=Decimal("100.00"),
            created_by=UserFactory(receptionist=True),
        )

        resp = receptionist_client.post(f"{self.LIST_URL}{bill.bill_id}/cancel/")
        assert resp.status_code == status.HTTP_200_OK
        bill.refresh_from_db()
        assert bill.status == "cancelled"

    def test_print_invoice_uses_configured_clinic_details(
        self, doctor_client, settings
    ):
        """M6: invoice shows the configured currency/clinic details, not SA hardcoded values."""
        from apps.billing.models import Bill

        settings.CLINIC_CURRENCY_SYMBOL = "US$"
        settings.CLINIC_NAME = "WelSpring Medical Centre"
        patient = PatientFactory()
        bill = Bill.objects.create(
            patient=patient,
            subtotal=Decimal("100.00"),
            created_by=UserFactory(receptionist=True),
        )
        resp = doctor_client.get(f"{self.LIST_URL}{bill.bill_id}/print/")
        assert resp.status_code == status.HTTP_200_OK
        html = resp.content.decode()
        assert "US$" in html and "WelSpring Medical Centre" in html
        # South-African remnants must be gone.
        assert "+27" not in html and "co.za" not in html and "FNB" not in html


@pytest.mark.django_db
class TestMedicalAidClaimWorkflow:
    """Test the full medical aid claim lifecycle: submit → approve → pay."""

    def test_approve_claim(self, receptionist_client):
        from apps.billing.models import Bill, MedicalAidClaim

        patient = PatientFactory(medical_aid_provider="CIMAS")
        bill = Bill.objects.create(
            patient=patient,
            subtotal=Decimal("500.00"),
            created_by=UserFactory(receptionist=True),
        )

        claim = MedicalAidClaim.objects.create(
            patient=patient,
            bill=bill,
            medical_aid_provider="CIMAS",
            member_number="MEM-123",
            claim_amount=Decimal("500.00"),
            status="submitted",
        )

        resp = receptionist_client.post(
            f"/api/billing/medical-aid-claims/{claim.claim_id}/approve/",
            {"approval_amount": "450.00"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        claim.refresh_from_db()
        assert claim.status == "approved"
        assert claim.approval_amount == Decimal("450.00")

    def test_reject_claim(self, receptionist_client):
        from apps.billing.models import Bill, MedicalAidClaim

        patient = PatientFactory()
        bill = Bill.objects.create(
            patient=patient,
            subtotal=Decimal("200.00"),
            created_by=UserFactory(receptionist=True),
        )

        claim = MedicalAidClaim.objects.create(
            patient=patient,
            bill=bill,
            medical_aid_provider="PSMAS",
            member_number="MEM-456",
            claim_amount=Decimal("200.00"),
            status="submitted",
        )

        resp = receptionist_client.post(
            f"/api/billing/medical-aid-claims/{claim.claim_id}/reject/",
            {"rejection_reason": "Insufficient coverage"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        claim.refresh_from_db()
        assert claim.status == "rejected"

    def test_mark_paid_creates_payment(self, receptionist_client):
        from apps.billing.models import Bill, MedicalAidClaim, Payment

        patient = PatientFactory()
        bill = Bill.objects.create(
            patient=patient,
            subtotal=Decimal("300.00"),
            created_by=UserFactory(receptionist=True),
        )

        claim = MedicalAidClaim.objects.create(
            patient=patient,
            bill=bill,
            medical_aid_provider="CIMAS",
            member_number="MEM-789",
            claim_amount=Decimal("300.00"),
            approval_amount=Decimal("280.00"),
            status="approved",
        )

        resp = receptionist_client.post(
            f"/api/billing/medical-aid-claims/{claim.claim_id}/mark_paid/",
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        claim.refresh_from_db()
        assert claim.status == "paid"

        # Verify payment was created
        payment = Payment.objects.filter(
            bill=bill, payment_method="medical_aid"
        ).first()
        assert payment is not None
        assert payment.amount == Decimal("280.00")
