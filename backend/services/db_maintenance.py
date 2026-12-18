"""
Production SQLite Maintenance, Online Backup & Integrity Verification Service (Phase 6).

Uses SQLite's native `.backup()` API so snapshots complete safely without blocking
WAL-mode concurrent API readers/writers, verifies structural integrity via
`PRAGMA integrity_check`, and manages local backup retention.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import func, select

from db.models import (
    DistrictTwinSnapshot,
    ForecastRecord,
    ForecastVerification,
    ProviderHealthEvent,
    SoilMoistureObservation,
    SyncRun,
)
from db.session import DATABASE_URL, DEFAULT_DB_PATH, get_db

BACKEND_DIR = Path(__file__).resolve().parents[1]
BACKUP_DIR = BACKEND_DIR / "datasets" / "backups"


def _resolve_sqlite_path() -> Path | None:
    if not DATABASE_URL.startswith("sqlite:///"):
        return None
    raw = DATABASE_URL.replace("sqlite:///", "", 1)
    return Path(raw) if raw else DEFAULT_DB_PATH


def get_db_health_report() -> dict[str, Any]:
    """Inspect database file stats, row counts across all core tables, and PRAGMA integrity_check."""
    db_path = _resolve_sqlite_path()
    integrity_status = "non_sqlite_backend"
    file_size_bytes = None
    wal_size_bytes = 0

    if db_path and db_path.exists():
        file_size_bytes = db_path.stat().st_size
        wal_path = Path(str(db_path) + "-wal")
        if wal_path.exists():
            wal_size_bytes = wal_path.stat().st_size
        conn = sqlite3.connect(str(db_path), timeout=10.0)
        try:
            row = conn.execute("PRAGMA integrity_check;").fetchone()
            integrity_status = str(row[0]) if row else "unknown"
        finally:
            conn.close()

    with get_db() as db:
        counts = {
            "sync_runs": int(db.scalar(select(func.count()).select_from(SyncRun)) or 0),
            "district_twin_snapshots": int(db.scalar(select(func.count()).select_from(DistrictTwinSnapshot)) or 0),
            "soil_moisture_observations": int(db.scalar(select(func.count()).select_from(SoilMoistureObservation)) or 0),
            "forecast_records": int(db.scalar(select(func.count()).select_from(ForecastRecord)) or 0),
            "forecast_verifications": int(db.scalar(select(func.count()).select_from(ForecastVerification)) or 0),
            "provider_health_events": int(db.scalar(select(func.count()).select_from(ProviderHealthEvent)) or 0),
        }

    backups: list[dict[str, Any]] = []
    if BACKUP_DIR.exists():
        for p in sorted(BACKUP_DIR.glob("climatetwin_backup_*.db"), reverse=True)[:10]:
            backups.append({
                "filename": p.name,
                "size_bytes": p.stat().st_size,
                "modified_utc": datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat(),
            })

    return {
        "database_dialect": "sqlite" if db_path else "external_sql",
        "database_path": str(db_path) if db_path else "configured_external_url",
        "integrity_check": integrity_status,
        "healthy": integrity_status == "ok",
        "file_size_bytes": file_size_bytes,
        "wal_size_bytes": wal_size_bytes,
        "table_row_counts": counts,
        "recent_backups": backups,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def create_sqlite_backup(keep_last: int = 5) -> dict[str, Any]:
    """Perform an atomic online SQLite `.backup()`, verify its integrity, and prune older backups."""
    db_path = _resolve_sqlite_path()
    if not db_path or not db_path.exists():
        return {"status": "skipped", "reason": "No local SQLite database file present."}

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = BACKUP_DIR / f"climatetwin_backup_{ts}.db"

    src_conn = sqlite3.connect(str(db_path), timeout=15.0)
    dst_conn = sqlite3.connect(str(dest))
    try:
        src_conn.backup(dst_conn)
        check_row = dst_conn.execute("PRAGMA integrity_check;").fetchone()
        backup_integrity = str(check_row[0]) if check_row else "unknown"
    finally:
        dst_conn.close()
        src_conn.close()

    # Prune backups beyond retention count
    all_backups = sorted(BACKUP_DIR.glob("climatetwin_backup_*.db"), reverse=True)
    pruned = 0
    for old in all_backups[keep_last:]:
        try:
            old.unlink()
            pruned += 1
        except Exception:
            pass

    return {
        "status": "ok" if backup_integrity == "ok" else "warning",
        "backup_file": dest.name,
        "backup_path": str(dest),
        "size_bytes": dest.stat().st_size,
        "integrity_check": backup_integrity,
        "pruned_old_backups": pruned,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
