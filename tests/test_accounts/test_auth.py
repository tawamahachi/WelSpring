"""
Tests for authentication flow — login, logout, token, lockout.
"""

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from tests.factories import UserFactory


@pytest.mark.django_db
class TestLogin:
    """Tests for the login endpoint."""

    URL = "/api/accounts/auth/login/"

    def test_login_success(self, api_client):
        user = UserFactory(username="loginuser")
        resp = api_client.post(
            self.URL, {"username": "loginuser", "password": "TestPass123!"}
        )
        assert resp.status_code == status.HTTP_200_OK
        assert "access" in resp.data
        assert "refresh" in resp.data
        assert resp.data["username"] == "loginuser"
        assert resp.data["role"] == user.role

    def test_login_wrong_password(self, api_client):
        UserFactory(username="loginuser2")
        resp = api_client.post(
            self.URL, {"username": "loginuser2", "password": "WrongPass!"}
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_login_nonexistent_user(self, api_client):
        resp = api_client.post(
            self.URL, {"username": "nobody", "password": "TestPass123!"}
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_login_inactive_user(self, api_client):
        UserFactory(username="inactive", is_active=False)
        resp = api_client.post(
            self.URL, {"username": "inactive", "password": "TestPass123!"}
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_login_creates_audit_log(self, api_client):
        from apps.accounts.models import AuditLog

        UserFactory(username="audituser")
        api_client.post(self.URL, {"username": "audituser", "password": "TestPass123!"})
        assert AuditLog.objects.filter(action="login").exists()

    def test_login_creates_login_history(self, api_client):
        from apps.accounts.models import LoginHistory

        UserFactory(username="histuser")
        api_client.post(self.URL, {"username": "histuser", "password": "TestPass123!"})
        assert LoginHistory.objects.filter(
            user__username="histuser", success=True
        ).exists()

    def test_login_missing_fields(self, api_client):
        resp = api_client.post(self.URL, {"username": "onlyuser"})
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_login_empty_payload(self, api_client):
        resp = api_client.post(self.URL, {})
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLogout:
    """Tests for the logout endpoint."""

    URL = "/api/accounts/auth/logout/"

    def test_logout_success(self, doctor_client):
        resp = doctor_client.post(self.URL)
        assert resp.status_code == status.HTTP_200_OK

    def test_logout_unauthenticated(self, api_client):
        resp = api_client.post(self.URL)
        assert resp.status_code in (
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        )

    def test_logout_creates_audit_log(self, doctor_client, doctor_user):
        from apps.accounts.models import AuditLog

        doctor_client.post(self.URL)
        assert AuditLog.objects.filter(user=doctor_user, action="logout").exists()


@pytest.mark.django_db
class TestPasswordChange:
    """Tests for the password change endpoint."""

    def _url(self, user_id):
        return f"/api/accounts/users/{user_id}/change_password/"

    def test_change_password_success(self, doctor_client, doctor_user):
        resp = doctor_client.post(
            self._url(doctor_user.user_id),
            {
                "old_password": "TestPass123!",
                "new_password": "NewPass456!",
                "new_password_confirm": "NewPass456!",
            },
        )
        assert resp.status_code == status.HTTP_200_OK
        doctor_user.refresh_from_db()
        assert doctor_user.check_password("NewPass456!")

    def test_change_password_wrong_old(self, doctor_client, doctor_user):
        resp = doctor_client.post(
            self._url(doctor_user.user_id),
            {
                "old_password": "WrongPass!",
                "new_password": "NewPass456!",
                "new_password_confirm": "NewPass456!",
            },
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_change_password_mismatch(self, doctor_client, doctor_user):
        resp = doctor_client.post(
            self._url(doctor_user.user_id),
            {
                "old_password": "TestPass123!",
                "new_password": "NewPass456!",
                "new_password_confirm": "DifferentPass!",
            },
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestCurrentUser:
    """Tests for the /me endpoint."""

    URL = "/api/accounts/users/me/"

    def test_get_current_user(self, doctor_client, doctor_user):
        resp = doctor_client.get(self.URL)
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["username"] == doctor_user.username

    def test_get_current_user_unauthenticated(self, api_client):
        resp = api_client.get(self.URL)
        assert resp.status_code in (
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        )
