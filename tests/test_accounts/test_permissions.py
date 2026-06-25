"""
Tests for DRF permission classes.
"""

import pytest
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from tests.factories import UserFactory
from welspring.permissions import (CanDispenseMedication,
                                   CanEditPatientRecords, CanManageBilling,
                                   CanManageInventory, CanPrescribe,
                                   CanRegisterPatient, CanViewPatientRecords,
                                   IsAdmin, IsDoctor, IsDoctorOrNurse,
                                   IsPharmacist, IsReceptionist, ReadOnly)


@pytest.fixture
def factory():
    return APIRequestFactory()


@pytest.fixture
def dummy_view():
    return APIView()


def _make_request(factory, user, method="get"):
    """Helper to create a DRF request with a user attached."""
    fn = getattr(factory, method)
    request = fn("/fake/")
    request.user = user
    return request


@pytest.mark.django_db
class TestIsAdmin:
    def test_admin_allowed(self, factory, dummy_view):
        user = UserFactory(admin=True)
        request = _make_request(factory, user)
        assert IsAdmin().has_permission(request, dummy_view) is True

    @pytest.mark.parametrize("role", ["doctor", "nurse", "receptionist", "pharmacist"])
    def test_non_admin_denied(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user)
        assert IsAdmin().has_permission(request, dummy_view) is False


@pytest.mark.django_db
class TestIsDoctor:
    def test_doctor_allowed(self, factory, dummy_view):
        user = UserFactory(doctor=True)
        request = _make_request(factory, user)
        assert IsDoctor().has_permission(request, dummy_view) is True

    def test_nurse_denied(self, factory, dummy_view):
        user = UserFactory(nurse=True)
        request = _make_request(factory, user)
        assert IsDoctor().has_permission(request, dummy_view) is False


@pytest.mark.django_db
class TestIsDoctorOrNurse:
    @pytest.mark.parametrize("role", ["doctor", "nurse"])
    def test_allowed(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user)
        assert IsDoctorOrNurse().has_permission(request, dummy_view) is True

    @pytest.mark.parametrize("role", ["receptionist", "pharmacist"])
    def test_denied(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user)
        assert IsDoctorOrNurse().has_permission(request, dummy_view) is False


@pytest.mark.django_db
class TestCanViewPatientRecords:
    @pytest.mark.parametrize("role", ["admin", "doctor", "nurse", "pharmacist"])
    def test_allowed(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user)
        assert CanViewPatientRecords().has_permission(request, dummy_view) is True

    def test_receptionist_denied(self, factory, dummy_view):
        user = UserFactory(receptionist=True)
        request = _make_request(factory, user)
        assert CanViewPatientRecords().has_permission(request, dummy_view) is False


@pytest.mark.django_db
class TestCanRegisterPatient:
    """Demographics/registration: front desk included, but it is NOT clinical access."""

    @pytest.mark.parametrize(
        "role", ["admin", "doctor", "nurse", "pharmacist", "receptionist"]
    )
    def test_demographics_view_allowed(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user, method="get")
        assert CanRegisterPatient().has_permission(request, dummy_view) is True

    @pytest.mark.parametrize("role", ["admin", "doctor", "nurse", "receptionist"])
    def test_register_allowed(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user, method="post")
        assert CanRegisterPatient().has_permission(request, dummy_view) is True

    def test_pharmacist_cannot_register(self, factory, dummy_view):
        user = UserFactory(pharmacist=True)
        request = _make_request(factory, user, method="post")
        assert CanRegisterPatient().has_permission(request, dummy_view) is False


@pytest.mark.django_db
class TestCanEditPatientRecords:
    @pytest.mark.parametrize("role", ["admin", "doctor", "nurse"])
    def test_write_allowed(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user, method="post")
        assert CanEditPatientRecords().has_permission(request, dummy_view) is True

    def test_pharmacist_read_allowed(self, factory, dummy_view):
        user = UserFactory(pharmacist=True)
        request = _make_request(factory, user, method="get")
        assert CanEditPatientRecords().has_permission(request, dummy_view) is True

    def test_pharmacist_write_denied(self, factory, dummy_view):
        user = UserFactory(pharmacist=True)
        request = _make_request(factory, user, method="post")
        assert CanEditPatientRecords().has_permission(request, dummy_view) is False


@pytest.mark.django_db
class TestCanPrescribe:
    @pytest.mark.parametrize("role", ["admin", "doctor"])
    def test_write_allowed(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user, method="post")
        assert CanPrescribe().has_permission(request, dummy_view) is True

    def test_nurse_write_denied(self, factory, dummy_view):
        user = UserFactory(nurse=True)
        request = _make_request(factory, user, method="post")
        assert CanPrescribe().has_permission(request, dummy_view) is False


@pytest.mark.django_db
class TestCanDispenseMedication:
    @pytest.mark.parametrize("role", ["admin", "pharmacist"])
    def test_allowed(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user)
        assert CanDispenseMedication().has_permission(request, dummy_view) is True

    def test_doctor_denied(self, factory, dummy_view):
        user = UserFactory(doctor=True)
        request = _make_request(factory, user)
        assert CanDispenseMedication().has_permission(request, dummy_view) is False


@pytest.mark.django_db
class TestCanManageBilling:
    @pytest.mark.parametrize("role", ["admin", "receptionist"])
    def test_write_allowed(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user, method="post")
        assert CanManageBilling().has_permission(request, dummy_view) is True

    def test_everyone_can_read(self, factory, dummy_view):
        user = UserFactory(doctor=True)
        request = _make_request(factory, user, method="get")
        assert CanManageBilling().has_permission(request, dummy_view) is True


@pytest.mark.django_db
class TestCanManageInventory:
    @pytest.mark.parametrize("role", ["admin", "pharmacist"])
    def test_write_allowed(self, factory, dummy_view, role):
        user = UserFactory(role=role)
        request = _make_request(factory, user, method="post")
        assert CanManageInventory().has_permission(request, dummy_view) is True

    def test_everyone_can_read(self, factory, dummy_view):
        user = UserFactory(nurse=True)
        request = _make_request(factory, user, method="get")
        assert CanManageInventory().has_permission(request, dummy_view) is True


@pytest.mark.django_db
class TestReadOnly:
    def test_get_allowed(self, factory, dummy_view):
        user = UserFactory()
        request = _make_request(factory, user, method="get")
        assert ReadOnly().has_permission(request, dummy_view) is True

    def test_post_denied(self, factory, dummy_view):
        user = UserFactory()
        request = _make_request(factory, user, method="post")
        assert ReadOnly().has_permission(request, dummy_view) is False
