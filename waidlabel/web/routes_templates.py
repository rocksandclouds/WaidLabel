from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import LABEL_KINDS, Template
from ..schemas import TemplateIn, TemplateOut, TemplatePatch, TemplateSummary, ThumbnailIn
from .safejson import SafeRoute
from .security import require_admin

router = APIRouter(route_class=SafeRoute, prefix="/api/templates", tags=["Templates"])

DEFAULT_DPMM = 8  # 203 dpi, wenn das Label keine Auflösung angibt


def _apply_label(tpl: Template, label: dict) -> None:
    """Label-JSON übernehmen; Vorschaubild und Größe daraus ableiten."""
    label = dict(label)
    thumb = label.pop("thumbnailBase64", None)
    label.pop("id", None)
    label.pop("timestamp", None)
    tpl.label = label
    if thumb:
        tpl.thumbnail = thumb
    size = label["label"]["size"]
    dpmm = label["label"].get("dpmm") or DEFAULT_DPMM
    tpl.width_mm = round(size["width"] / dpmm, 1)
    tpl.height_mm = round(size["height"] / dpmm, 1)


def _get(db: Session, template_id: int) -> Template:
    tpl = db.get(Template, template_id)
    if tpl is None:
        raise HTTPException(404, "Template nicht gefunden")
    return tpl


@router.get("", response_model=list[TemplateSummary])
def list_templates(kind: str | None = None, db: Session = Depends(get_db)):
    q = select(Template)
    if kind in LABEL_KINDS:
        q = q.where(Template.kind.in_((kind, "any")))
    return db.scalars(q.order_by(Template.kind, Template.name)).all()


@router.post("/restore-defaults", dependencies=[Depends(require_admin)])
def restore_defaults(db: Session = Depends(get_db)):
    from ..seed import restore_default_templates

    return {"restored": restore_default_templates(db)}


@router.get("/{template_id}", response_model=TemplateOut)
def get_template(template_id: int, db: Session = Depends(get_db)):
    return _get(db, template_id)


@router.post("", response_model=TemplateOut, status_code=201, dependencies=[Depends(require_admin)])
def create_template(body: TemplateIn, db: Session = Depends(get_db)):
    tpl = Template(name=body.name.strip(), kind=body.kind)
    _apply_label(tpl, body.label)
    db.add(tpl)
    db.commit()
    return tpl


@router.patch("/{template_id}", response_model=TemplateOut, dependencies=[Depends(require_admin)])
def update_template(template_id: int, body: TemplatePatch, db: Session = Depends(get_db)):
    tpl = _get(db, template_id)
    if body.name is not None:
        tpl.name = body.name.strip()
    if body.kind is not None:
        tpl.kind = body.kind
    if body.label is not None:
        TemplateIn.model_validate({"name": tpl.name, "label": body.label})
        _apply_label(tpl, body.label)
    tpl.is_default = False
    db.commit()
    return tpl


@router.put("/{template_id}/thumbnail", status_code=204, dependencies=[Depends(require_admin)])
def set_thumbnail(template_id: int, body: ThumbnailIn, db: Session = Depends(get_db)):
    """Vorschaubild setzen (z. B. automatisch erzeugt); markiert das Template nicht als bearbeitet."""
    tpl = _get(db, template_id)
    tpl.thumbnail = body.thumbnail
    db.commit()


@router.post("/{template_id}/duplicate", response_model=TemplateOut, status_code=201, dependencies=[Depends(require_admin)])
def duplicate_template(template_id: int, db: Session = Depends(get_db)):
    src = _get(db, template_id)
    tpl = Template(
        name=f"{src.name} (Kopie)", kind=src.kind, width_mm=src.width_mm, height_mm=src.height_mm,
        label=src.label, thumbnail=src.thumbnail,
    )
    db.add(tpl)
    db.commit()
    return tpl


@router.delete("/{template_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_template(template_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, template_id))
    db.commit()
