"""
Regression tests for the password-expiry flow:
  - PasswordExpiryMiddleware must run AFTER MessageMiddleware (else messages.warning
    raises MessageFailure -> 500 on every frontend page for an expired user).
  - create_user must stamp password_changed_at so new accounts aren't treated as
    immediately expired (NULL == expired).
"""

import pytest
from django.utils import timezone

from tests.factories import UserFactory


@pytest.mark.django_db
def test_expired_password_frontend_redirects_without_message_crash(client):
    from apps.accounts.models import User

    UserFactory(username="exp_user")  # password 'TestPass123!'
    u = User.objects.get(username="exp_user")
    u.password_changed_at = timezone.now() - timezone.timedelta(days=100)
    u.save(update_fields=["password_changed_at"])

    assert client.login(username="exp_user", password="TestPass123!")
    resp = client.get("/")  # dashboard — previously raised MessageFailure (500)
    assert resp.status_code == 302
    # Expired users are sent to the change-password page (not bounced to login).
    assert "/accounts/change-password/" in resp["Location"]


@pytest.mark.django_db
def test_change_password_page_loads(client):
    UserFactory(username="cp_user")
    assert client.login(username="cp_user", password="TestPass123!")
    resp = client.get("/accounts/change-password/", SERVER_NAME="localhost")
    assert resp.status_code == 200


@pytest.mark.django_db
def test_change_password_success_updates_and_keeps_session(client):
    from apps.accounts.models import User

    UserFactory(username="cp_ok")
    assert client.login(username="cp_ok", password="TestPass123!")
    resp = client.post(
        "/accounts/change-password/",
        {
            "old_password": "TestPass123!",
            "new_password": "BrandNew456!",
            "new_password_confirm": "BrandNew456!",
        },
        SERVER_NAME="localhost",
    )
    assert resp.status_code == 302 and "/" in resp["Location"]
    u = User.objects.get(username="cp_ok")
    assert u.check_password("BrandNew456!")
    assert not u.is_password_expired()
    # Still authenticated (session hash updated) — dashboard no longer redirects to change-password.
    assert client.get("/", SERVER_NAME="localhost").status_code == 200


@pytest.mark.django_db
def test_change_password_wrong_current_rejected(client):
    from apps.accounts.models import User

    UserFactory(username="cp_bad")
    assert client.login(username="cp_bad", password="TestPass123!")
    resp = client.post(
        "/accounts/change-password/",
        {
            "old_password": "WrongPass!",
            "new_password": "BrandNew456!",
            "new_password_confirm": "BrandNew456!",
        },
        SERVER_NAME="localhost",
    )
    assert resp.status_code == 200  # re-renders with error, no redirect
    assert User.objects.get(username="cp_bad").check_password("TestPass123!")


@pytest.mark.django_db
def test_create_user_sets_password_changed_at():
    from apps.accounts.models import User

    u = User.objects.create_user(
        username="freshie",
        email="f@example.com",
        password="TestPass123!",
        full_name="Fresh User",
        role="nurse",
    )
    assert u.password_changed_at is not None
    assert u.is_password_expired() is False


@pytest.mark.django_db
def test_create_superuser_not_immediately_expired():
    from apps.accounts.models import User

    su = User.objects.create_superuser(
        username="root",
        email="root@example.com",
        password="TestPass123!",
        full_name="Root",
    )
    assert su.is_password_expired() is False
