from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Setting
from ..schemas import SettingsIn, SettingsOut
from ..seed import BUSINESS_FIELDS, PRINT_DEFAULTS

router = APIRouter(prefix="/api/settings", tags=["Einstellungen"])

# Diese Platzhalter belegt der Wizard selbst; Betriebsfelder dürfen sie nicht überschreiben
RESERVED_KEYS = {
    "tier", "teilstueck", "gewicht", "gewicht_g", "gewicht_kg", "datum", "bezeichnung",
    "sorte", "zubereitung", "zutaten", "anzahl", "nr", "dt", "piktogramme",
}


def _value(db: Session, key: str, default):
    row = db.get(Setting, key)
    return row.value if row is not None and row.value is not None else default


def _read(db: Session) -> SettingsOut:
    return SettingsOut(
        business_fields=_value(db, "business_fields", BUSINESS_FIELDS),
        print_defaults=_value(db, "print_defaults", PRINT_DEFAULTS),
    )


@router.get("", response_model=SettingsOut)
def get_settings(db: Session = Depends(get_db)):
    return _read(db)


@router.put("", response_model=SettingsOut)
def put_settings(body: SettingsIn, db: Session = Depends(get_db)):
    if body.business_fields is not None:
        keys = [f.key for f in body.business_fields]
        if len(keys) != len(set(keys)):
            raise HTTPException(422, "Platzhalter-Namen müssen eindeutig sein")
        reserved = sorted(set(keys) & RESERVED_KEYS)
        if reserved:
            raise HTTPException(422, f"Reservierte Platzhalter: {', '.join(reserved)}")
        db.merge(Setting(key="business_fields", value=[f.model_dump() for f in body.business_fields]))
    if body.print_defaults is not None:
        db.merge(Setting(key="print_defaults", value=body.print_defaults))
    db.commit()
    return _read(db)
