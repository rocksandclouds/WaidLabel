"""Sichern, Wiederherstellen und Löschen der Bewegungsdaten."""

import shutil
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from .. import archive
from ..access import claim
from ..auth import Login
from ..backup import backup_dir, run_backup
from ..config import get_settings
from ..db import get_db, session_scope
from ..models import Animal, AnimalPhoto, Batch, PrintJob, StockItem, StockMove, StockPlacement, User
from ..schemas import BackupFile, ClearIn, MovementCounts, RestoreIn, RestoreOut
from .safejson import SafeRoute
from .security import current_login, require_admin, require_fresh


def _sqlite_only() -> None:
    if not get_settings().db_url.startswith("sqlite:///"):
        raise HTTPException(501, "Nur mit der eingebauten Datenbank (SQLite) möglich")


router = APIRouter(route_class=SafeRoute, prefix="/api/backup", tags=["Sicherung"], dependencies=[Depends(require_admin), Depends(_sqlite_only)])


@router.get("", response_model=list[BackupFile])
def list_backups():
    return [
        BackupFile(name=f.name, size=f.stat().st_size, created_at=datetime.fromtimestamp(f.stat().st_mtime, timezone.utc))
        for f in archive.list_backups()
    ]


@router.get("/download", response_class=FileResponse, dependencies=[Depends(require_fresh)])
def download():
    work = archive.temp_dir()
    try:
        target = work / "sicherung.zip"
        archive.create(target)
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise
    return FileResponse(
        target, media_type="application/zip", filename=f"WaidLabel-Sicherung_{datetime.now():%Y-%m-%d_%H%M}.zip",
        headers={"Cache-Control": "no-store"}, background=BackgroundTask(shutil.rmtree, work, ignore_errors=True),
    )


def _restore(path, login: Login) -> RestoreOut:
    try:
        previous = archive.restore_archive(path).name
    except archive.ArchiveError as e:
        raise HTTPException(422, str(e)) from e
    with session_scope() as db:
        # Sicherungen aus 1.x kennen keine Besitzer; der Name ist eindeutig, die ID kann sich geändert haben
        claim(db, db.scalars(select(User).where(User.username == login.username)).one())
        db.commit()
    return RestoreOut(previous=previous)


@router.post("/restore", response_model=RestoreOut, dependencies=[Depends(require_fresh)])
def restore_from_server(body: RestoreIn, login: Login = Depends(current_login)):
    """eine der Sicherungen auf dem Server"""
    if not archive.BACKUP_RX.match(body.name) or not (backup_dir() / body.name).is_file():
        raise HTTPException(404, "Sicherung nicht gefunden")
    return _restore(backup_dir() / body.name, login)


@router.post("/upload", response_model=RestoreOut, dependencies=[Depends(require_fresh)])
async def restore_upload(request: Request, login: Login = Depends(current_login)):
    """Sicherungsdatei als Inhalt der Anfrage (.zip oder .db)"""
    # verhindert zugleich, dass eine fremde Webseite ungefragt etwas hochlädt (löst im Browser eine CORS-Prüfung aus)
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "Sicherungsdatei erwartet")
    work = archive.temp_dir()
    try:
        path = work / "upload"
        with open(path, "wb") as f:
            async for chunk in request.stream():
                f.write(chunk)
        return await run_in_threadpool(_restore, path, login)
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ------------------------------------------------------------------ Bewegungsdaten


def _counts(db: Session) -> MovementCounts:
    def n(model) -> int:
        return db.scalar(select(func.count()).select_from(model)) or 0

    return MovementCounts(stock=n(StockItem), animals=n(Animal), batches=n(Batch), history=n(PrintJob))


@router.get("/movements", response_model=MovementCounts)
def movement_counts(db: Session = Depends(get_db)):
    return _counts(db)


@router.post("/movements/clear", response_model=RestoreOut, dependencies=[Depends(require_fresh)])
def clear_movements(body: ClearIn, db: Session = Depends(get_db)):
    """Bewegungsdaten löschen; Stammdaten, Rezepte, Templates, Lagerorte und Einstellungen bleiben"""
    with archive.lock:
        if "stock" not in body.areas and {"animals", "batches"} & set(body.areas) and _counts(db).stock:
            raise HTTPException(409, "Strecke und Chargen lassen sich nur zusammen mit dem Bestand löschen")
        db.rollback()
        safety = run_backup("vor-loeschen")
        models = {
            "stock": (StockMove, StockPlacement, StockItem),
            "animals": (AnimalPhoto, Animal),
            "batches": (Batch,),
            "history": (PrintJob,),
        }
        for area, tables in models.items():
            if area in body.areas:
                for model in tables:
                    db.execute(delete(model))
        db.commit()
        archive.discard_unused_photos()
    return RestoreOut(previous=safety.name)
