import json
import re
from datetime import date, datetime, timezone
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, field_validator, model_validator

# SQLite speichert Zeitstempel ohne Zeitzone; gespeichert wird immer UTC (models.utcnow)
UTCDateTime = Annotated[datetime, AfterValidator(lambda v: v if v.tzinfo else v.replace(tzinfo=timezone.utc))]

MasterKind = Literal["species", "cut", "sausage_type", "sausage_style", "household_item", "animal_type"]
LabelKind = Literal["meat", "sausage", "household"]
TemplateKind = Literal["meat", "sausage", "household", "any"]


def _small(v: dict[str, Any]) -> dict[str, Any]:
    if len(json.dumps(v)) > 200_000:
        raise ValueError("Zu viele Daten")
    return v


# frei aufgebaute Wizard-Daten, in der Größe begrenzt
JsonData = Annotated[dict[str, Any], AfterValidator(_small)]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RecipeRow(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    grams: float | None = Field(default=None, ge=0)
    # Anteil (%) auf dem Label angeben; ohne Haken nur der Name (Reihenfolge nach Gewicht bleibt)
    show_percent: bool = True
    # auf dem Label zusammengefasst unter diesem Namen (z. B. Einzelgewürze → "Gewürze")
    label_group: str | None = Field(default=None, max_length=100)
    # Fettanteil in % (nur für die Fettberechnung, z. B. Speck); leer = zählt nicht
    fat_percent: float | None = Field(default=None, ge=0, le=100)


class MasterItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    sort: int | None = None
    active: bool = True
    group: str | None = Field(default=None, max_length=100)
    recipe: Annotated[list[RecipeRow], Field(max_length=200)] | None = None

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name darf nicht leer sein")
        return v


class MasterItemOut(ORM):
    id: int
    kind: str
    name: str
    sort: int
    active: bool
    group: str | None
    recipe: list[RecipeRow] | None


class IdsIn(BaseModel):
    ids: list[int] = Field(max_length=5000)


THUMBNAIL = r"^data:image/(png|jpeg|webp);base64,"
MAX_THUMBNAIL = 2_000_000


def _between(v: Any, low: float, high: float) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and low <= v <= high


class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    kind: TemplateKind = "any"
    # niimblue ExportedLabelTemplate ({canvas, label, thumbnailBase64?, …})
    label: dict[str, Any]

    @field_validator("label")
    @classmethod
    def _check_label(cls, v: dict[str, Any]) -> dict[str, Any]:
        canvas = v.get("canvas")
        label = v.get("label")
        if not isinstance(canvas, dict) or not isinstance(canvas.get("objects"), list):
            raise ValueError("label.canvas.objects fehlt – kein niimblue-Label?")
        size = label.get("size") if isinstance(label, dict) else None
        if not isinstance(size, dict) or not all(_between(size.get(k), 1, 20_000) for k in ("width", "height")):
            raise ValueError("label.label.size fehlt – kein niimblue-Label?")
        if label.get("dpmm") is not None and not _between(label["dpmm"], 1, 100):
            raise ValueError("Auflösung des Labels ist ungültig")
        thumb = v.get("thumbnailBase64")
        if thumb and not (isinstance(thumb, str) and len(thumb) <= MAX_THUMBNAIL and re.match(THUMBNAIL, thumb)):
            raise ValueError("Vorschaubild ist ungültig")
        return v


class TemplatePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    kind: TemplateKind | None = None
    label: dict[str, Any] | None = None


class ThumbnailIn(BaseModel):
    thumbnail: str = Field(pattern=THUMBNAIL, max_length=MAX_THUMBNAIL)


class TemplateSummary(ORM):
    id: int
    name: str
    kind: str
    width_mm: float | None
    height_mm: float | None
    dpi: int | None = None
    thumbnail: str | None
    is_default: bool
    updated_at: UTCDateTime


class TemplateOut(TemplateSummary):
    label: dict[str, Any]


class PrintJobIn(BaseModel):
    kind: LabelKind
    title: str = Field(default="", max_length=300)
    template_id: int | None = None
    production_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    data: JsonData
    label_count: int = Field(ge=0, le=100_000)
    reprint_of: int | None = None


class PrintJobOut(ORM):
    id: int
    kind: str
    title: str
    template_id: int | None
    template_name: str
    production_date: str | None
    data: dict[str, Any]
    label_count: int
    reprint_of: int | None
    created_at: UTCDateTime


class PrintJobPage(BaseModel):
    items: list[PrintJobOut]
    total: int


def _iso_date(v: str) -> str:
    try:
        return date.fromisoformat(v).isoformat()
    except ValueError as e:
        raise ValueError("Datum muss JJJJ-MM-TT sein") from e


IsoDate = Annotated[str, AfterValidator(_iso_date)]
Trimmed = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class AnimalIn(BaseModel):
    species: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    sex: Literal["m", "w"] | None = None
    animal_type: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = ""
    harvested_on: IsoDate
    hunter: Trimmed = ""
    place: Trimmed = ""
    dressed_weight_g: int | None = Field(default=None, gt=0, le=1_000_000)
    # Position des Erlegeorts in Grad
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    # nur für den Erfasser sichtbar: das ganze Stück bzw. der Erlegeort
    private: bool = False
    place_private: bool = False

    @model_validator(mode="after")
    def _position(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Position braucht Breite und Länge")
        return self


class PhotoIn(BaseModel):
    """im Browser verkleinertes Foto und Vorschaubild, beide als JPEG-Data-URL"""

    image: str = Field(max_length=8_000_000)
    thumb: str = Field(max_length=400_000)
    private: bool = False


class PhotoPatch(BaseModel):
    private: bool


class PhotoOut(ORM):
    id: int
    name: str
    private: bool


class AnimalOut(AnimalIn, ORM):
    id: int
    photos: list[PhotoOut] = []
    # Erfasser; `mine`: Privates setzen, `can_edit`: bearbeiten (auch Administratoren)
    creator: str = ""
    mine: bool = False
    can_edit: bool = False


class BatchIn(BaseModel):
    # leer beim Anlegen = nächste freie Nummer
    number: int | None = Field(default=None, ge=1, le=1_000_000)
    produced_on: IsoDate
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class BatchOut(ORM):
    id: int
    number: int
    produced_on: str
    note: str
    can_edit: bool = False


class NextNumber(BaseModel):
    number: int


class LocationIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    external: bool = False
    max_age_days: int | None = Field(default=None, ge=1, le=36500)
    active: bool = True

    @model_validator(mode="after")
    def _external_without_age(self):
        if self.external:
            self.max_age_days = None
        return self


class NewLocation(LocationIn):
    # fehlt = eigenes Hauptlager
    store_id: int | None = None


class LocationOut(ORM):
    # negativ = kein Lagerort, sondern „in diesem Lager nicht eingelagert“ (access.py)
    id: int
    store_id: int
    # leer = eigenes Hauptlager
    store_name: str = ""
    # Besitzer des Lagers, beim Übergeben angezeigt
    owner: str = ""
    level: str
    # hier darf eingelagert bzw. hierhin übergeben werden
    can_put: bool = True
    name: str
    external: bool
    max_age_days: int | None
    sort: int
    active: bool


# Großschreibung vor der Prüfung (StringConstraints(to_upper) prüft das Muster vorher)
StockCode = Annotated[
    str,
    BeforeValidator(lambda v: v.strip().upper() if isinstance(v, str) else v),
    StringConstraints(pattern=r"^[2-9A-HJKMNP-Z]{6}$"),
]


ShareLevel = Literal["view", "take"]


class ShareIn(ORM):
    user_id: str = Field(max_length=32)
    level: ShareLevel


class StoreIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    share_all: ShareLevel | None = None
    shares: list[ShareIn] = Field(default=[], max_length=500)


class StoreOut(BaseModel):
    id: int
    name: str
    owner: str
    main: bool
    level: str
    # nur für den Besitzer
    share_all: ShareLevel | None = None
    shares: list[ShareIn] = []


class Member(ORM):
    id: str
    display_name: str


class PlacementIn(BaseModel):
    # Lagerort; null = im eigenen Lager nicht eingelagert, negativ = im Lager mit dieser ID (access.py)
    location_id: int | None = None
    quantity: int = Field(ge=1, le=10_000)


class StockItemIn(BaseModel):
    code: StockCode
    kind: Literal["meat", "sausage"]
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    data: JsonData
    produced_on: IsoDate
    animal_id: int | None = None
    batch_id: int | None = None
    placements: list[PlacementIn] = Field(min_length=1, max_length=200)


class StockBookIn(BaseModel):
    """Einbuchen; mit `job` wird im selben Schritt der Historien-Eintrag angelegt."""

    items: list[StockItemIn] = Field(min_length=1, max_length=500)
    job: PrintJobIn | None = None


class PlacementOut(ORM):
    location_id: int | None
    quantity: int
    since: str
    # noch nicht eingelagert und von jemand anderem übergeben: dessen Name
    given_by: str = ""


class StockItemOut(ORM):
    id: int
    code: str
    kind: str
    title: str
    data: dict[str, Any]
    produced_on: str
    animal: AnimalOut | None
    batch: BatchOut | None
    placements: list[PlacementOut]
    # Packungen in Lagern, die nicht freigegeben sind
    elsewhere: int = 0
    can_delete: bool = False


class StockMoveOut(ORM):
    id: int
    action: str
    quantity: int
    from_name: str
    to_name: str
    by_name: str
    can_undo: bool = False
    created_at: UTCDateTime


class StockItemDetail(StockItemOut):
    moves: list[StockMoveOut]


class StockBookOut(BaseModel):
    items: list[StockItemOut]
    job: PrintJobOut | None


class CodesIn(BaseModel):
    count: int = Field(ge=1, le=500)


class CodesOut(BaseModel):
    codes: list[str]


class TakeIn(PlacementIn):
    pass


class MoveIn(BaseModel):
    from_id: int | None = None
    to_id: int | None = None
    quantity: int = Field(ge=1, le=10_000)


class InventoryIn(BaseModel):
    """Gezählte Mengen an einem Lagerort; nicht genannte Codes gelten dort als fehlend."""

    location_id: int
    counts: dict[StockCode, Annotated[int, Field(ge=0, le=10_000)]] = Field(max_length=20_000)


class InventoryOut(BaseModel):
    # Packungen: ausgebucht (fehlen), von woanders hierher umgebucht, zusätzlich gefunden
    missing: int
    moved: int
    added: int


def _public_url(v: str) -> str:
    v = v.strip().rstrip("/")
    if not v:
        return ""
    parts = urlsplit(v)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.query or parts.fragment:
        raise ValueError("Adresse muss mit https:// beginnen, z. B. https://waidlabel.example.de")
    return v


class BusinessField(BaseModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,31}$")
    label: str = Field(default="", max_length=200)
    value: str = Field(default="", max_length=2000)


def _unique(value: list[str]) -> list[str]:
    if len(value) != len(set(value)):
        raise ValueError("Einträge müssen eindeutig sein")
    return value


# Kartenarten der Strecke (Adressen dazu im Frontend, core/map.ts)
MapLayer = Literal["osm", "topo", "bayern", "esri"]


class SettingsOut(BaseModel):
    business_fields: list[BusinessField]
    print_defaults: dict[str, Any]
    # Adresse für QR-Codes ("" = Adresse, unter der die App gerade geöffnet ist)
    public_url: str
    # Nummer der ersten Wurst-Charge (danach fortlaufend)
    batch_start: int
    # angebotene Karten, die erste erscheint zuerst
    map_layers: list[MapLayer]


class SettingsIn(BaseModel):
    business_fields: Annotated[list[BusinessField], Field(max_length=100)] | None = None
    print_defaults: JsonData | None = None
    public_url: Annotated[str, Field(max_length=200), AfterValidator(_public_url)] | None = None
    batch_start: int | None = Field(default=None, ge=1, le=1_000_000)
    map_layers: Annotated[list[MapLayer], Field(min_length=1), AfterValidator(_unique)] | None = None


class BackupFile(BaseModel):
    name: str
    size: int
    created_at: UTCDateTime


class RestoreIn(BaseModel):
    name: str = Field(max_length=100)


class RestoreOut(BaseModel):
    # vorher angelegte Sicherung des bisherigen Stands
    previous: str


class MovementCounts(BaseModel):
    stock: int
    animals: int
    batches: int
    history: int


class ClearIn(BaseModel):
    areas: Annotated[list[Literal["stock", "animals", "batches", "history"]], Field(min_length=1)]


# ------------------------------------------------------------------ Benutzer und Anmeldung

Username = Annotated[
    str,
    BeforeValidator(lambda v: v.strip().lower() if isinstance(v, str) else v),
    StringConstraints(pattern=r"^[a-z0-9][a-z0-9._-]{1,39}$"),
]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Token = Annotated[str, StringConstraints(min_length=20, max_length=100)]
Role = Literal["admin", "user"]


def _password(v: str) -> str:
    if len(v) < 12:
        raise ValueError("Das Passwort braucht mindestens 12 Zeichen")
    if len(set(v)) < 5:
        raise ValueError("Das Passwort ist zu einfach")
    return v


NewPassword = Annotated[str, StringConstraints(max_length=200), AfterValidator(_password)]


class PasswordIn(BaseModel):
    # absichtlich ohne weitere Regeln: falsche Angaben sollen alle dieselbe Meldung ergeben
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)
    code: str = Field(max_length=40)


class ConfirmIn(BaseModel):
    password: str = Field(max_length=200)
    code: str = Field(max_length=40)


class PasskeyAnswer(BaseModel):
    """Antwort des Browsers (`PublicKeyCredential` als JSON) auf eine offene Anfrage"""

    challenge: Token
    credential: dict[str, Any]


class PasskeyOptions(BaseModel):
    challenge: str
    options: dict[str, Any]


class NewPasskey(PasskeyAnswer):
    name: DisplayName = "Passkey"


class NewPasswordIn(BaseModel):
    password: NewPassword
    # offene Einrichtung der Code-App und erster Code daraus
    challenge: Token
    code: str = Field(max_length=40)


class LinkIn(BaseModel):
    token: Token


class LinkOut(BaseModel):
    username: str
    display_name: str
    # noch nie angemeldet: Benutzername darf gewählt werden
    first: bool


class LinkProfile(LinkIn):
    username: Username
    display_name: DisplayName


class LinkPassword(LinkProfile, NewPasswordIn):
    pass


class LinkPasskey(LinkProfile, NewPasskey):
    pass


class TotpOut(BaseModel):
    challenge: str
    secret: str
    uri: str


class RecoveryOut(BaseModel):
    recovery_codes: list[str]


class Me(BaseModel):
    id: str
    username: str
    display_name: str
    role: str


class AuthState(BaseModel):
    # noch kein Konto: Anleitung für den ersten Link zeigen
    setup_needed: bool
    # Adresse, unter der Passkeys gehen ("" = noch nicht festgelegt)
    origin: str
    user: Me | None
    # für Administratoren: Proxy davor, dem nicht vertraut wird
    untrusted_proxy: str | None = None
    # Serverversion, nur für Angemeldete
    version: str | None = None


class PasskeyOut(ORM):
    id: int
    name: str
    created_at: UTCDateTime
    last_used: UTCDateTime | None


class SessionOut(BaseModel):
    id: int
    user_agent: str
    ip: str
    created: UTCDateTime
    seen: UTCDateTime
    current: bool


class AccountOut(BaseModel):
    user: Me
    has_password: bool
    recovery_left: int
    passkeys: list[PasskeyOut]
    sessions: list[SessionOut]


class ProfileIn(BaseModel):
    display_name: DisplayName


class UserIn(BaseModel):
    username: Username
    display_name: DisplayName
    role: Role = "user"


class UserPatch(BaseModel):
    display_name: DisplayName | None = None
    role: Role | None = None
    active: bool | None = None


class UserOut(BaseModel):
    id: str
    username: str
    display_name: str
    role: str
    active: bool
    last_login: UTCDateTime | None
    has_password: bool
    passkeys: int
    # offener Einladungslink gültig bis
    link_expires: UTCDateTime | None


class NewLink(BaseModel):
    token: str
    expires: UTCDateTime


class NewUser(BaseModel):
    user: UserOut
    link: NewLink


class AuthEventOut(ORM):
    id: int
    at: UTCDateTime
    name: str
    action: str
    detail: str
    ip: str
