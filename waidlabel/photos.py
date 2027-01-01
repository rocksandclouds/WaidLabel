"""Erlegerfotos als Dateien in `data/photos` (die Datenbank kennt nur die Namen).

Nicht in der Datenbank, sonst enthielte jede tägliche Sicherung alle Bilder. Dateien werden nie überschrieben;
nach dem Löschen bleiben sie so lange liegen wie die Sicherungen, damit eine zurückgespielte sie noch findet.
"""

import base64
import binascii
import secrets
import shutil
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import AnimalPhoto

MIN_FREE = 300 * 1024 * 1024
_PREFIX = "data:image/jpeg;base64,"


def photo_dir() -> Path:
    return get_settings().data_dir / "photos"


def photo_path(name: str, thumb: bool = False) -> Path:
    return photo_dir() / f"{name}{'-t' if thumb else ''}.jpg"


def decode_jpeg(data_url: str) -> bytes:
    """Data-URL → JPEG-Daten; ValueError, wenn es kein JPEG ist"""
    if not data_url.startswith(_PREFIX):
        raise ValueError("Nur JPEG-Bilder")
    try:
        data = base64.b64decode(data_url[len(_PREFIX):], validate=True)
    except binascii.Error as e:
        raise ValueError("Bild ist beschädigt") from e
    if not data.startswith(b"\xff\xd8\xff"):
        raise ValueError("Nur JPEG-Bilder")
    return data


def has_space() -> bool:
    """Reserve für Datenbank und Sicherungen: Fotos dürfen die Platte nicht füllen"""
    photo_dir().mkdir(parents=True, exist_ok=True)
    return shutil.disk_usage(photo_dir()).free > MIN_FREE


def save(image: bytes, thumb: bytes) -> str:
    photo_dir().mkdir(parents=True, exist_ok=True)
    name = secrets.token_hex(16)
    photo_path(name).write_bytes(image)
    photo_path(name, thumb=True).write_bytes(thumb)
    return name


def discard(name: str) -> None:
    """Als gelöscht vormerken: ab jetzt läuft die Aufbewahrungsfrist"""
    for path in (photo_path(name), photo_path(name, thumb=True)):
        if path.is_file():
            path.touch()


def prune(db: Session, keep_days: int | None = None) -> list[Path]:
    """Dateien ohne Eintrag löschen, wenn sie älter als die Aufbewahrungsfrist sind"""
    keep_days = get_settings().backup_keep_days if keep_days is None else keep_days
    limit = time.time() - keep_days * 86400
    used = set(db.scalars(select(AnimalPhoto.name)))
    removed = []
    for f in sorted(photo_dir().glob("*.jpg")):
        if f.stem.removesuffix("-t") not in used and f.stat().st_mtime < limit:
            f.unlink()
            removed.append(f)
    return removed
