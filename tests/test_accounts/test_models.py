"""
Tests for accounts models — User, AuditLog, LoginHistory.
"""

import pytest
from django.utils import timezone

from tests.factories import UserFactory


@pytest.mark.django_db
class TestUserModel:
    """Tests for the custom User model."""

    def test_create_user(self):
        user = UserFactory(username="testuser", role="doctor")
        assert user.username == "testuser"
        assert user.role == "doctor"
        assert user.is_active is True
        assert user.is_staff is True
        assert user.check_password("TestPass123!")

    def test_create_superuser(self):
        user = UserFactory(admin=True, username="superadmin")
        assert user.role == "admin"
        assert user.is_superuser is True
        assert user.is_staff is True

    def test_full_name(self):
        user = UserFactory(full_name="Dr. John Smith")
        assert user.get_full_name() == "Dr. John Smith"

    def test_short_name(self):
        user = UserFactory(username="jsmith")
        assert user.get_short_name() == "jsmith"

    def test_string_representation(self):
        user = UserFactory(full_name="Jane Doe", username="jdoe")
        assert str(user) == "Jane Doe (jdoe)"

    # ── Password expiry ──

    def test_password_not_expired_when_recently_changed(self):
        user = UserFactory(password_changed_at=timezone.now())
        assert user.is_password_expired() is False

    def test_password_expired_when_never_changed(self):
        user = UserFactory(password_changed_at=None)
        assert user.is_password_expired() is True

    def test_password_expired_after_90_days(self):
        user = UserFactory(
            password_changed_at=timezone.now() - timezone.timedelta(days=91)
        )
        assert user.is_password_expired() is True

    def test_password_not_expired_at_89_days(self):
        user = UserFactory(
            password_changed_at=timezone.now() - timezone.timedelta(days=89)
        )
        assert user.is_password_expired() is False

    # ── Account lockout ──

    def test_account_not_locked_by_default(self):
        user = UserFactory()
        assert user.is_account_locked() is False

    def test_account_locked_after_5_failed_attempts(self):
        user = UserFactory()
        for _ in range(5):
            user.record_failed_login()
        assert user.is_account_locked() is True
        assert user.failed_login_attempts == 5
        assert user.locked_until is not None

    def test_account_not_locked_after_4_failed_attempts(self):
        user = UserFactory()
        for _ in range(4):
            user.record_failed_login()
        assert user.is_account_locked() is False
        assert user.failed_login_attempts == 4

    def test_reset_failed_login_attempts(self):
        user = UserFactory()
        for _ in range(5):
            user.record_failed_login()
        user.reset_failed_login_attempts()
        assert user.failed_login_attempts == 0
        assert user.locked_until is None
        assert user.is_account_locked() is False

    def test_account_unlocks_after_timeout(self):
        user = UserFactory()
        for _ in range(5):
            user.record_failed_login()
        # Simulate lock expiry
        user.locked_until = timezone.now() - timezone.timedelta(minutes=1)
        user.save()
        assert user.is_account_locked() is False

    def test_failed_count_resets_after_lock_expiry(self):
        """After a lock expires, a new failed attempt starts a fresh count
        (not an immediate re-lock at the stale count of 5)."""
        user = UserFactory()
        for _ in range(5):
            user.record_failed_login()
        # Lock has expired
        user.locked_until = timezone.now() - timezone.timedelta(minutes=1)
        user.save()

        user.record_failed_login()
        assert user.failed_login_attempts == 1
        assert user.is_account_locked() is False

    # ── Role-based permission checks ──

    @pytest.mark.parametrize(
        "role,expected",
        [
            ("admin", True),
            ("doctor", True),
            ("nurse", True),
            ("receptionist", False),
            ("pharmacist", True),
        ],
    )
    def test_can_view_patient_records(self, role, expected):
        user = UserFactory(role=role)
        assert user.can_view_patient_records() is expected

    @pytest.mark.parametrize(
        "role,expected",
        [
            ("admin", True),
            ("doctor", True),
            ("nurse", True),
            ("receptionist", False),
            ("pharmacist", False),
        ],
    )
    def test_can_edit_patient_records(self, role, expected):
        user = UserFactory(role=role)
        assert user.can_edit_patient_records() is expected

    @pytest.mark.parametrize(
        "role,expected",
        [
            ("admin", True),
            ("doctor", True),
            ("nurse", True),
            ("receptionist", True),  # front desk views demographics
            ("pharmacist", True),
        ],
    )
    def test_can_access_demographics(self, role, expected):
        user = UserFactory(role=role)
        assert user.can_access_demographics() is expected

    @pytest.mark.parametrize(
        "role,expected",
        [
            ("admin", True),
            ("doctor", True),
            ("nurse", True),
            ("receptionist", True),  # front desk registers patients
            ("pharmacist", False),
        ],
    )
    def test_can_register_patients(self, role, expected):
        user = UserFactory(role=role)
        assert user.can_register_patients() is expected

    @pytest.mark.parametrize(
        "role,expected",
        [
            ("admin", True),
            ("doctor", True),
            ("nurse", False),
            ("receptionist", False),
            ("pharmacist", False),
        ],
    )
    def test_can_prescribe(self, role, expected):
        user = UserFactory(role=role)
        assert user.can_prescribe() is expected

    @pytest.mark.parametrize(
        "role,expected",
        [
            ("admin", True),
            ("doctor", False),
            ("pharmacist", True),
        ],
    )
    def test_can_dispense_medication(self, role, expected):
        user = UserFactory(role=role)
        assert user.can_dispense_medication() is expected

    @pytest.mark.parametrize(
        "role,expected",
        [
            ("admin", True),
            ("receptionist", True),
            ("doctor", False),
        ],
    )
    def test_can_manage_billing(self, role, expected):
        user = UserFactory(role=role)
        assert user.can_manage_billing() is expected

    @pytest.mark.parametrize(
        "role,expected",
        [
            ("admin", True),
            ("pharmacist", True),
            ("doctor", False),
        ],
    )
    def test_can_manage_inventory(self, role, expected):
        user = UserFactory(role=role)
        assert user.can_manage_inventory() is expected


@pytest.mark.django_db
class TestAuditLog:
    """Tests for the AuditLog model."""

    def test_create_audit_log(self):
        from apps.accounts.models import AuditLog

        user = UserFactory()
        log = AuditLog.objects.create(
            user=user,
            action="login",
            resource_type="user",
            resource_id=str(user.user_id),
            ip_address="127.0.0.1",
        )
        assert log.log_id is not None
        assert log.action == "login"
        assert log.timestamp is not None

    def test_audit_log_ordering(self):
        from apps.accounts.models import AuditLog

        user = UserFactory()
        AuditLog.objects.create(user=user, action="login")
        AuditLog.objects.create(user=user, action="logout")
        logs = AuditLog.objects.all()
        assert logs[0].action == "logout"  # Most recent first


@pytest.mark.django_db
class TestLoginHistory:
    """Tests for the LoginHistory model."""

    def test_create_login_history(self):
        from apps.accounts.models import LoginHistory

        user = UserFactory()
        history = LoginHistory.objects.create(
            user=user,
            ip_address="192.168.1.1",
            user_agent="Mozilla/5.0",
            success=True,
        )
        assert history.login_id is not None
        assert history.success is True
