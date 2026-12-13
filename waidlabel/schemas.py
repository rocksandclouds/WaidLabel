from datetime import datetime, timezone
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

# SQLite speichert Zeitstempel ohne Zeitzone; gespeichert wird immer UTC (models.utcnow)
UTCDateTime = Annotated[datetime, AfterValidator(lambda v: v if v.tzinfo else v.replace(tzinfo=timezone.utc))]

MasterKind = Literal["species", "cut", "sausage_type", "sausage_style", "household_item"]
LabelKind = Literal["meat", "sausage", "household"]
TemplateKind = Literal["meat", "sausage", "household", "any"]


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
    recipe: list[RecipeRow] | None = None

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
    ids: list[int]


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
        if not isinstance(size, dict) or not size.get("width") or not size.get("height"):
            raise ValueError("label.label.size fehlt – kein niimblue-Label?")
        return v


class TemplatePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    kind: TemplateKind | None = None
    label: dict[str, Any] | None = None


class ThumbnailIn(BaseModel):
    thumbnail: str = Field(pattern=r"^data:image/(png|jpeg|webp);base64,", max_length=2_000_000)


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
    title: str = ""
    template_id: int | None = None
    production_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    data: dict[str, Any]
    label_count: int = Field(ge=0)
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


class BusinessField(BaseModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,31}$")
    label: str = ""
    value: str = ""


class SettingsOut(BaseModel):
    business_fields: list[BusinessField]
    print_defaults: dict[str, Any]


class SettingsIn(BaseModel):
    business_fields: list[BusinessField] | None = None
    print_defaults: dict[str, Any] | None = None
