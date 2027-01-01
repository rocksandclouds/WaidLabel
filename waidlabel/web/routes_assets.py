"""Eigene Schriftarten, Icons/Logos (niimblue-Format) und Piktogramme, zentral für alle Geräte."""

from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Setting
from .safejson import SafeRoute
from .security import require_admin

router = APIRouter(route_class=SafeRoute, prefix="/api/assets", tags=["Schriften & Icons"])

AssetKind = Literal["fonts", "icons", "pictograms"]
# Pflichtfelder je Eintrag (niimblue UserFont / UserIcon)
REQUIRED = {
    "fonts": ("family", "mimeType", "gzippedDataB64"),
    "icons": ("name", "data"),
    # Piktogramme zusätzlich mit "keywords" (Liste von Suchbegriffen)
    "pictograms": ("name", "data"),
}
MAX_BYTES = 20 * 1024 * 1024


@router.get("/{kind}")
def get_assets(kind: AssetKind, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    row = db.get(Setting, f"assets_{kind}")
    return row.value if row is not None and isinstance(row.value, list) else []


@router.put("/{kind}", dependencies=[Depends(require_admin)])
def put_assets(
    kind: AssetKind, items: list[dict[str, Any]] = Body(...), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    size = 0
    for item in items:
        for field in REQUIRED[kind]:
            if not isinstance(item.get(field), str) or not item[field]:
                raise HTTPException(422, f"Feld '{field}' fehlt")
        size += sum(len(v) for v in item.values() if isinstance(v, str))
    if size > MAX_BYTES:
        raise HTTPException(413, "Zu groß (max. 20 MB insgesamt)")
    db.merge(Setting(key=f"assets_{kind}", value=items))
    db.commit()
    return items


@router.post("/pictograms/restore-defaults", dependencies=[Depends(require_admin)])
def restore_pictograms(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    from ..seed import pictogram_assets

    items = pictogram_assets()
    db.merge(Setting(key="assets_pictograms", value=items))
    db.commit()
    return items
