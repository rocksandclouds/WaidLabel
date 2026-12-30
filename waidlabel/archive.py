"""Vollsicherung (Datenbank + Erlegerfotos als ZIP) und Wiederherstellen im laufenden Betrieb."""

import re
import shutil
import sqlite3
import tempfile
import threading
import zipfile
from pathlib import Path

from sqlalchemy import select

from . import db as database
from . import photos
from .backup import backup_dir, db_file, restore, run_backup
from .config import get_settings
from .models import AnimalPhoto

DB_NAME = "waidlabel.db"
PHOTO_RX = re.compile(r"^photos/([0-9a-f]{32}(?:-t)?\.jpg)$")
BACKUP_RX = re.compile(r"^waidlabel-\d{8}-\d{6}(-[a-z0-9-]+)?\.db$")

# Wiederherstellen und Löschen nie gleichzeitig
lock = threading.Lock()


class ArchiveError(ValueError):
    """Datei passt nicht; die Meldung geht an den Benutzer"""


def temp_dir() -> Path:
    """im Datenverzeichnis: /tmp ist oft klein oder liegt im Arbeitsspeicher"""
    get_settings().data_dir.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="tmp-", dir=get_settings().data_dir))


def create(target: Path) -> None:
    copy = target.with_suffix(".db")
    with sqlite3.connect(db_file()) as s, sqlite3.connect(copy) as t:
        s.backup(t)
    with sqlite3.connect(copy) as con:
        names = [r[0] for r in con.execute("SELECT name FROM animal_photos")]
    with zipfile.ZipFile(target, "w") as z:
        z.write(copy, DB_NAME, zipfile.ZIP_DEFLATED)
        for name in names:
            for path in (photos.photo_path(name), photos.photo_path(name, thumb=True)):
                if path.is_file():
                    z.write(path, f"photos/{path.name}", zipfile.ZIP_STORED)
    copy.unlink()


def list_backups() -> list[Path]:
    return sorted((f for f in backup_dir().glob("*.db") if BACKUP_RX.match(f.name)), key=lambda f: f.name, reverse=True)


def _check_and_migrate(path: Path) -> None:
    """Arbeitskopie prüfen und auf den aktuellen Stand bringen – die laufende Datenbank bleibt bis dahin unberührt"""
    from alembic.script import ScriptDirectory

    from .cli import upgrade

    try:
        con = sqlite3.connect(path)
        try:
            ok = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            if not {"alembic_version", "master_items", "templates", "print_jobs", "settings"} <= tables:
                raise ArchiveError("Das ist keine WaidLabel-Sicherung")
            row = con.execute("SELECT version_num FROM alembic_version").fetchone()
        finally:
            con.close()
    except sqlite3.DatabaseError as e:
        raise ArchiveError("Das ist keine WaidLabel-Sicherung") from e
    if not ok or row is None:
        raise ArchiveError("Die Sicherung ist beschädigt")
    known = {r.revision for r in ScriptDirectory(str(Path(__file__).parent / "migrations")).walk_revisions()}
    if row[0] not in known:
        raise ArchiveError("Die Sicherung stammt aus einer neueren WaidLabel-Version – bitte zuerst aktualisieren")
    upgrade(f"sqlite:///{path.resolve()}")


def _unpack(path: Path, work: Path) -> Path:
    """Datenbank in das Arbeitsverzeichnis, Fotos an ihren Platz (vorhandene bleiben, Namen sind eindeutig)"""
    candidate = work / "candidate.db"
    if not zipfile.is_zipfile(path):
        shutil.copyfile(path, candidate)
        return candidate
    try:
        with zipfile.ZipFile(path) as z:
            members = [i for i in z.infolist() if i.filename == DB_NAME or PHOTO_RX.match(i.filename)]
            if DB_NAME not in {i.filename for i in members}:
                raise ArchiveError("Das ist keine WaidLabel-Sicherung")
            if sum(i.file_size for i in members) > shutil.disk_usage(work).free:
                raise ArchiveError("Nicht genug Speicherplatz für die Sicherung")
            staged = work / "photos"
            staged.mkdir()
            for info in members:
                m = PHOTO_RX.match(info.filename)
                with z.open(info) as src, open(staged / m[1] if m else candidate, "wb") as dst:
                    shutil.copyfileobj(src, dst)
    except (zipfile.BadZipFile, EOFError, OSError, RuntimeError) as e:
        raise ArchiveError("Die Sicherung ist beschädigt") from e
    return candidate


def restore_archive(path: Path) -> Path:
    """Sicherung (.zip oder .db) einspielen; liefert die vorher angelegte Sicherung des bisherigen Stands"""
    from .cli import run_seed

    work = temp_dir()
    try:
        with lock:
            candidate = _unpack(path, work)
            _check_and_migrate(candidate)
            safety = run_backup("vor-wiederherstellung")
            if (work / "photos").is_dir():
                photos.photo_dir().mkdir(parents=True, exist_ok=True)
                for f in (work / "photos").iterdir():
                    if not (photos.photo_dir() / f.name).exists():
                        shutil.move(f, photos.photo_dir() / f.name)
            # offene Verbindungen schließen, danach baut die App sie neu auf
            database.get_engine().dispose()
            restore(candidate)
            database.get_engine().dispose()
            run_seed()
            discard_unused_photos()
            return safety
    finally:
        shutil.rmtree(work, ignore_errors=True)


def discard_unused_photos() -> None:
    """Nicht mehr verwendete Fotos vormerken: Die Sicherung von eben braucht sie bis zum Ablauf der Frist"""
    with database.session_scope() as db:
        used = set(db.scalars(select(AnimalPhoto.name)))
    for f in photos.photo_dir().glob("*.jpg"):
        if f.stem.removesuffix("-t") not in used:
            f.touch()
