"""
Tests for the database backup management command (M3 — data-loss protection).
"""

import os
import time
from pathlib import Path

from django.core.management import call_command

from apps.accounts.management.commands.backup_database import (BACKUP_PREFIX,
                                                               Command)


def test_backup_sqlite_creates_copy(tmp_path, settings):
    """The sqlite branch copies the database file into BACKUP_DIR."""
    src = tmp_path / "db.sqlite3"
    src.write_bytes(b"SQLite format 3\x00 fake db contents")

    backups = tmp_path / "backups"
    settings.BACKUP_DIR = str(backups)
    settings.BACKUP_RETENTION_DAYS = 30
    # Point the 'default' DB at the fake file; the sqlite branch only copies it
    # (no connection is opened), so this does not touch the real test database.
    settings.DATABASES = {
        **settings.DATABASES,
        "default": {
            **settings.DATABASES["default"],
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(src),
        },
    }

    call_command("backup_database")

    files = list(backups.glob(f"{BACKUP_PREFIX}*.sqlite3"))
    assert len(files) == 1
    assert files[0].read_bytes() == src.read_bytes()


def test_prune_removes_only_expired_backups(tmp_path):
    """Backups older than the retention window are deleted; recent ones kept."""
    recent = tmp_path / f"{BACKUP_PREFIX}recent.sqlite3"
    old = tmp_path / f"{BACKUP_PREFIX}old.sqlite3"
    recent.write_text("keep")
    old.write_text("drop")
    past = time.time() - 40 * 86400  # 40 days ago
    os.utime(old, (past, past))

    pruned = Command._prune_old_backups(Path(tmp_path), retention_days=30)

    assert pruned == 1
    assert recent.exists()
    assert not old.exists()
