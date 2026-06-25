"""Backfill password_changed_at for existing users where it is NULL.

Without this, pre-existing accounts (e.g. a superuser created before the
set_password fix) have password_changed_at = NULL and are treated as
permanently password-expired, which locks them out of the frontend.
"""

from django.db import migrations


def backfill_password_changed_at(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    from django.utils import timezone

    User.objects.filter(password_changed_at__isnull=True).update(
        password_changed_at=timezone.now()
    )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_permission_rolepermission"),
    ]

    operations = [
        migrations.RunPython(backfill_password_changed_at, migrations.RunPython.noop),
    ]
