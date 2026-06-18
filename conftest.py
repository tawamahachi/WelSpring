"""
Root conftest.py for WelSpring test suite.
Provides shared fixtures for all test modules.
"""
import pytest
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token

from tests.factories import (
    UserFactory,
    PatientFactory,
    VisitFactory,
    PrescriptionFactory,
    PrescriptionItemFactory,
)


# ── User fixtures (one per role) ──────────────────────────────────────────


@pytest.fixture
def admin_user(db):
    """Create an admin user."""
    return UserFactory(admin=True, username="admin_test")


@pytest.fixture
def doctor_user(db):
    """Create a doctor user."""
    return UserFactory(doctor=True, username="doctor_test")


@pytest.fixture
def nurse_user(db):
    """Create a nurse user."""
    return UserFactory(nurse=True, username="nurse_test")


@pytest.fixture
def receptionist_user(db):
    """Create a receptionist user."""
    return UserFactory(receptionist=True, username="receptionist_test")


@pytest.fixture
def pharmacist_user(db):
    """Create a pharmacist user."""
    return UserFactory(pharmacist=True, username="pharmacist_test")


# ── API client fixtures ──────────────────────────────────────────────────


@pytest.fixture
def api_client():
    """Return an unauthenticated DRF APIClient."""
    return APIClient()


@pytest.fixture
def admin_client(admin_user):
    """Return an APIClient authenticated as admin."""
    client = APIClient()
    token, _ = Token.objects.get_or_create(user=admin_user)
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


@pytest.fixture
def doctor_client(doctor_user):
    """Return an APIClient authenticated as doctor."""
    client = APIClient()
    token, _ = Token.objects.get_or_create(user=doctor_user)
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


@pytest.fixture
def nurse_client(nurse_user):
    """Return an APIClient authenticated as nurse."""
    client = APIClient()
    token, _ = Token.objects.get_or_create(user=nurse_user)
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


@pytest.fixture
def receptionist_client(receptionist_user):
    """Return an APIClient authenticated as receptionist."""
    client = APIClient()
    token, _ = Token.objects.get_or_create(user=receptionist_user)
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


@pytest.fixture
def pharmacist_client(pharmacist_user):
    """Return an APIClient authenticated as pharmacist."""
    client = APIClient()
    token, _ = Token.objects.get_or_create(user=pharmacist_user)
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


# ── Domain fixtures ──────────────────────────────────────────────────────


@pytest.fixture
def patient(db, doctor_user):
    """Create a test patient."""
    return PatientFactory(created_by=doctor_user)


@pytest.fixture
def visit(db, patient, doctor_user):
    """Create a test visit."""
    return VisitFactory(patient=patient, practitioner=doctor_user)


@pytest.fixture
def prescription(db, visit, doctor_user):
    """Create a test prescription with items."""
    rx = PrescriptionFactory(visit=visit, patient=visit.patient, prescribed_by=doctor_user)
    PrescriptionItemFactory(prescription=rx, medication_name="Amoxicillin", quantity_prescribed=21)
    PrescriptionItemFactory(prescription=rx, medication_name="Paracetamol", quantity_prescribed=10)
    return rx


# ── Test __init__.py marker ──────────────────────────────────────────────
# conftest.py is auto-discovered by pytest, no __init__.py needed
