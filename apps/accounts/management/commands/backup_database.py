"""
Database backup management command.

Backs up the configured database into BACKUP_DIR and prunes backups older than
BACKUP_RETENTION_DAYS. Supports PostgreSQL (pg_dump, gzip) and SQLite (file copy).

Run manually:   python manage.py backup_database
Scheduled:      via Celery Beat (see CELERY_BEAT_SCHEDULE) -> apps.accounts.tasks.backup_database_task
"""

import gzip
import os
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

BACKUP_PREFIX = "welspring_"


class Command(BaseCommand):
    help = "Back up the database to BACKUP_DIR and prune backups older than BACKUP_RETENTION_DAYS."

    def handle(self, *args, **options):
        backup_dir = Path(settings.BACKUP_DIR)
        backup_dir.mkdir(parents=True, exist_ok=True)

        db = settings.DATABASES["default"]
        engine = db.get("ENGINE", "")
        ts = timezone.now().strftime("%Y%m%d_%H%M%S")

        if "sqlite3" in engine:
            target = backup_dir / f"{BACKUP_PREFIX}{ts}.sqlite3"
            self._backup_sqlite(db["NAME"], target)
        elif "postgresql" in engine:
            target = backup_dir / f"{BACKUP_PREFIX}{ts}.sql.gz"
            self._backup_postgres(db, target)
        else:
            raise CommandError(f"Unsupported database engine for backup: {engine}")

        pruned = self._prune_old_backups(backup_dir, settings.BACKUP_RETENTION_DAYS)
        self.stdout.write(
            self.style.SUCCESS(
                f"Backup written to {target}; pruned {pruned} expired backup(s)."
            )
        )

    @staticmethod
    def _backup_sqlite(db_name, target: Path):
        source = Path(db_name)
        if not source.exists():
            raise CommandError(f"SQLite database not found: {source}")
        shutil.copy2(source, target)

    @staticmethod
    def _backup_postgres(db, target: Path):
        env = os.environ.copy()
        if db.get("PASSWORD"):
            env["PGPASSWORD"] = db["PASSWORD"]
        cmd = [
            "pg_dump",
            "-h",
            db.get("HOST") or "localhost",
            "-p",
            str(db.get("PORT") or 5432),
            "-U",
            db.get("USER") or "",
            db.get("NAME"),
        ]
        try:
            proc = subprocess.run(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, check=True
            )
        except FileNotFoundError:
            raise CommandError(
                "pg_dump not found — install postgresql-client in the runtime image."
            )
        except subprocess.CalledProcessError as exc:
            raise CommandError(
                f"pg_dump failed: {exc.stderr.decode(errors='replace')[:500]}"
            )
        with gzip.open(target, "wb") as fh:
            fh.write(proc.stdout)

    @staticmethod
    def _prune_old_backups(backup_dir: Path, retention_days: int) -> int:
        cutoff = timezone.now() - timedelta(days=retention_days)
        pruned = 0
        for path in backup_dir.glob(f"{BACKUP_PREFIX}*"):
            mtime = timezone.datetime.fromtimestamp(
                path.stat().st_mtime, tz=timezone.get_current_timezone()
            )
            if mtime < cutoff:
                path.unlink()
                pruned += 1
        return pruned
