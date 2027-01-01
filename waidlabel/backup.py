"""SQLite-Sicherung per Online-Backup-API (konsistent auch bei laufendem Dienst)."""

import sqlite3
import time
from datetime import datetime
from pathlib import Path

from .config import get_settings


def db_file() -> Path:
    url = get_settings().db_url
    if not url.startswith("sqlite:///"):
        raise RuntimeError("Backup unterstützt nur SQLite")
    return Path(url.removeprefix("sqlite:///"))


def backup_dir() -> Path:
    return get_settings().data_dir / "backups"


def run_backup(note: str = "") -> Path:
    """`note` steht im Dateinamen, z. B. `vor-loeschen`"""
    src = db_file()
    target_dir = backup_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    base = f"waidlabel-{datetime.now():%Y%m%d-%H%M%S}{f'-{note}' if note else ''}"
    target = target_dir / f"{base}.db"
    # nie eine vorhandene Sicherung überschreiben (zwei in derselben Sekunde)
    n = 1
    while target.exists():
        n += 1
        target = target_dir / f"{base}-{n}.db"
    # enthält auch Zugangsdaten: nur für den Dienst lesbar
    target.touch(mode=0o600)
    with sqlite3.connect(src) as s, sqlite3.connect(target) as t:
        s.backup(t)
    return target


def prune(keep_days: int | None = None) -> list[Path]:
    keep_days = get_settings().backup_keep_days if keep_days is None else keep_days
    limit = time.time() - keep_days * 86400
    removed = []
    for f in sorted(backup_dir().glob("waidlabel-*.db")):
        if f.stat().st_mtime < limit:
            f.unlink()
            removed.append(f)
    return removed


def restore(path: Path) -> None:
    """Sicherung zurückspielen (Dienst vorher stoppen!)."""
    dst = db_file()
    with sqlite3.connect(path) as s, sqlite3.connect(dst) as t:
        s.backup(t)
