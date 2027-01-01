from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import MasterItem
from ..schemas import (
    IdsIn, MasterItemIn, MasterItemOut, MasterKind,
)
from .safejson import SafeRoute
from .security import require_admin

router = APIRouter(route_class=SafeRoute, prefix="/api", tags=["Stammdaten"])


def _recipe(body: MasterItemIn) -> list[dict] | None:
    return [r.model_dump() for r in body.recipe] if body.recipe else None


@router.get("/master/{kind}", response_model=list[MasterItemOut])
def list_items(kind: MasterKind, include_inactive: bool = False, db: Session = Depends(get_db)):
    q = select(MasterItem).where(MasterItem.kind == kind)
    if not include_inactive:
        q = q.where(MasterItem.active.is_(True))
    return db.scalars(q.order_by(MasterItem.sort, MasterItem.name)).all()


@router.post("/master/{kind}", response_model=MasterItemOut, status_code=201, dependencies=[Depends(require_admin)])
def create_item(kind: MasterKind, body: MasterItemIn, db: Session = Depends(get_db)):
    sort = body.sort
    if sort is None:
        sort = (db.scalar(select(func.max(MasterItem.sort)).where(MasterItem.kind == kind)) or 0) + 10
    item = MasterItem(
        kind=kind, name=body.name, sort=sort, active=body.active, group=body.group, recipe=_recipe(body)
    )
    db.add(item)
    db.commit()
    return item


def _get_item(db: Session, kind: str, item_id: int) -> MasterItem:
    item = db.get(MasterItem, item_id)
    if item is None or item.kind != kind:
        raise HTTPException(404, "Eintrag nicht gefunden")
    return item


@router.put("/master/{kind}/{item_id}", response_model=MasterItemOut, dependencies=[Depends(require_admin)])
def update_item(kind: MasterKind, item_id: int, body: MasterItemIn, db: Session = Depends(get_db)):
    item = _get_item(db, kind, item_id)
    item.name = body.name
    item.active = body.active
    item.group = body.group
    item.recipe = _recipe(body)
    if body.sort is not None:
        item.sort = body.sort
    db.commit()
    return item


@router.delete("/master/{kind}/{item_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_item(kind: MasterKind, item_id: int, db: Session = Depends(get_db)):
    db.delete(_get_item(db, kind, item_id))
    db.commit()


@router.post("/master/{kind}/restore-defaults", response_model=list[MasterItemOut], dependencies=[Depends(require_admin)])
def restore_defaults(kind: MasterKind, db: Session = Depends(get_db)):
    """Alle Einträge dieses Bereichs durch die Startwerte ersetzen."""
    from ..seed import restore_master

    restore_master(db, kind)
    return db.scalars(select(MasterItem).where(MasterItem.kind == kind).order_by(MasterItem.sort)).all()


@router.post("/master/{kind}/delete", status_code=204, dependencies=[Depends(require_admin)])
def delete_many(kind: MasterKind, body: IdsIn, db: Session = Depends(get_db)):
    """Mehrere Einträge auf einmal löschen (z. B. nicht benötigte Musterdaten)."""
    for item in db.scalars(select(MasterItem).where(MasterItem.kind == kind, MasterItem.id.in_(body.ids))):
        db.delete(item)
    db.commit()


@router.post("/master/{kind}/reorder", status_code=204, dependencies=[Depends(require_admin)])
def reorder(kind: MasterKind, body: IdsIn, db: Session = Depends(get_db)):
    for pos, item_id in enumerate(body.ids):
        item = _get_item(db, kind, item_id)
        item.sort = pos * 10
    db.commit()
