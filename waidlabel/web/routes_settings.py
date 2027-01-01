from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..access import PERSONAL, main_store
from ..auth import Login
from ..db import get_db
from ..models import Setting, User, UserSetting
from ..schemas import SettingsIn, SettingsOut
from ..seed import BUSINESS_FIELDS, PRINT_DEFAULTS
from .safejson import SafeRoute
from .security import current_login, require_fresh

router = APIRouter(route_class=SafeRoute, prefix="/api/settings", tags=["Einstellungen"])

# Diese Platzhalter belegt der Wizard selbst; Betriebsfelder dürfen sie nicht überschreiben
RESERVED_KEYS = {
    "tier", "teilstueck", "gewicht", "gewicht_g", "gewicht_kg", "datum", "bezeichnung",
    "sorte", "zubereitung", "zutaten", "anzahl", "nr", "dt", "piktogramme",
    "code", "qr", "charge", "chargennr", "wildtyp", "erlegedatum", "erleger", "erlegeort",
}


def _value(db: Session, key: str, default):
    row = db.get(Setting, key)
    return row.value if row is not None and row.value is not None else default


def _fields(db: Session, login: Login) -> list:
    """Eigene Betriebsfelder; am Anfang die üblichen Felder ohne die Angaben anderer"""
    own = db.get(UserSetting, (login.user_id, "business_fields"))
    if own is not None:
        return own.value
    start = {f["key"]: f["value"] for f in BUSINESS_FIELDS}
    return [{**f, "value": start.get(f["key"], "")} for f in _value(db, "business_fields", BUSINESS_FIELDS)]


def _read(db: Session, login: Login) -> SettingsOut:
    # übernimmt beim ersten Mal die Angaben aus der Zeit vor den Benutzern
    main_store(db, db.get(User, login.user_id))
    own_print = db.get(UserSetting, (login.user_id, "print_defaults"))
    return SettingsOut(
        business_fields=_fields(db, login),
        print_defaults=own_print.value if own_print else _value(db, "print_defaults", PRINT_DEFAULTS),
        public_url=_value(db, "public_url", ""),
        batch_start=_value(db, "batch_start", 1),
        map_layers=_value(db, "map_layers", ["osm", "topo", "bayern", "esri"]),
    )


@router.get("", response_model=SettingsOut)
def get_settings(login: Login = Depends(current_login), db: Session = Depends(get_db)):
    return _read(db, login)


@router.put("", response_model=SettingsOut)
def put_settings(body: SettingsIn, request: Request, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    # persönlich sind nur Betriebsfelder und Druckvorgaben, der Rest gilt für alle
    if not login.is_admin and body.model_fields_set - set(PERSONAL):
        raise HTTPException(403, "Das dürfen nur Administratoren")
    if body.public_url is not None and body.public_url != _value(db, "public_url", ""):
        # an ihr hängen die Passkeys aller Benutzer und die QR-Codes
        require_fresh(request)
    if body.business_fields is not None:
        keys = [f.key for f in body.business_fields]
        if len(keys) != len(set(keys)):
            raise HTTPException(422, "Platzhalter-Namen müssen eindeutig sein")
        reserved = sorted(set(keys) & RESERVED_KEYS)
        if reserved:
            raise HTTPException(422, f"Reservierte Platzhalter: {', '.join(reserved)}")
        db.merge(UserSetting(user_id=login.user_id, key="business_fields", value=[f.model_dump() for f in body.business_fields]))
    if body.print_defaults is not None:
        db.merge(UserSetting(user_id=login.user_id, key="print_defaults", value=body.print_defaults))
    if body.public_url is not None:
        db.merge(Setting(key="public_url", value=body.public_url))
    if body.batch_start is not None:
        db.merge(Setting(key="batch_start", value=body.batch_start))
    if body.map_layers is not None:
        db.merge(Setting(key="map_layers", value=body.map_layers))
    db.commit()
    return _read(db, login)
