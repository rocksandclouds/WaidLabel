from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import MasterItem, Recipe
from ..schemas import (
    MasterItemIn, MasterItemOut, MasterKind, RecipeIn, RecipeOut, ReorderIn,
)

router = APIRouter(prefix="/api", tags=["Stammdaten"])


@router.get("/master/{kind}", response_model=list[MasterItemOut])
def list_items(kind: MasterKind, include_inactive: bool = False, db: Session = Depends(get_db)):
    q = select(MasterItem).where(MasterItem.kind == kind)
    if not include_inactive:
        q = q.where(MasterItem.active.is_(True))
    return db.scalars(q.order_by(MasterItem.sort, MasterItem.name)).all()


@router.post("/master/{kind}", response_model=MasterItemOut, status_code=201)
def create_item(kind: MasterKind, body: MasterItemIn, db: Session = Depends(get_db)):
    sort = body.sort
    if sort is None:
        sort = (db.scalar(select(func.max(MasterItem.sort)).where(MasterItem.kind == kind)) or 0) + 10
    item = MasterItem(kind=kind, name=body.name, sort=sort, active=body.active, group=body.group)
    db.add(item)
    db.commit()
    return item


def _get_item(db: Session, kind: str, item_id: int) -> MasterItem:
    item = db.get(MasterItem, item_id)
    if item is None or item.kind != kind:
        raise HTTPException(404, "Eintrag nicht gefunden")
    return item


@router.put("/master/{kind}/{item_id}", response_model=MasterItemOut)
def update_item(kind: MasterKind, item_id: int, body: MasterItemIn, db: Session = Depends(get_db)):
    item = _get_item(db, kind, item_id)
    item.name = body.name
    item.active = body.active
    item.group = body.group
    if body.sort is not None:
        item.sort = body.sort
    db.commit()
    return item


@router.delete("/master/{kind}/{item_id}", status_code=204)
def delete_item(kind: MasterKind, item_id: int, db: Session = Depends(get_db)):
    db.delete(_get_item(db, kind, item_id))
    db.commit()


@router.post("/master/{kind}/reorder", status_code=204)
def reorder(kind: MasterKind, body: ReorderIn, db: Session = Depends(get_db)):
    for pos, item_id in enumerate(body.ids):
        item = _get_item(db, kind, item_id)
        item.sort = pos * 10
    db.commit()


@router.get("/recipes", response_model=list[RecipeOut])
def list_recipes(db: Session = Depends(get_db)):
    return db.scalars(select(Recipe).order_by(Recipe.sausage_type, Recipe.sausage_style)).all()


@router.post("/recipes", response_model=RecipeOut, status_code=201)
def create_recipe(body: RecipeIn, db: Session = Depends(get_db)):
    recipe = Recipe(**body.model_dump())
    db.add(recipe)
    db.commit()
    return recipe


@router.put("/recipes/{recipe_id}", response_model=RecipeOut)
def update_recipe(recipe_id: int, body: RecipeIn, db: Session = Depends(get_db)):
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise HTTPException(404, "Rezept nicht gefunden")
    for k, v in body.model_dump().items():
        setattr(recipe, k, v)
    db.commit()
    return recipe


@router.delete("/recipes/{recipe_id}", status_code=204)
def delete_recipe(recipe_id: int, db: Session = Depends(get_db)):
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise HTTPException(404, "Rezept nicht gefunden")
    db.delete(recipe)
    db.commit()
