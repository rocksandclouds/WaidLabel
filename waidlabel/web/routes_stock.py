"""Lagerverwaltung: erlegte Stücke (Strecke), Wurst-Chargen, Lagerorte."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Animal, Batch, Location, Setting
from ..schemas import (
    AnimalIn, AnimalOut, BatchIn, BatchOut, IdsIn, LocationIn, LocationOut, NextNumber,
)

router = APIRouter(prefix="/api", tags=["Lager"])


def _get(db: Session, model, item_id: int):
    item = db.get(model, item_id)
    if item is None:
        raise HTTPException(404, "Eintrag nicht gefunden")
    return item


# ------------------------------------------------------------------ Strecke


@router.get("/animals", response_model=list[AnimalOut])
def list_animals(db: Session = Depends(get_db)):
    return db.scalars(select(Animal).order_by(Animal.harvested_on.desc(), Animal.id.desc())).all()


@router.post("/animals", response_model=AnimalOut, status_code=201)
def create_animal(body: AnimalIn, db: Session = Depends(get_db)):
    animal = Animal(**body.model_dump())
    db.add(animal)
    db.commit()
    return animal


@router.put("/animals/{animal_id}", response_model=AnimalOut)
def update_animal(animal_id: int, body: AnimalIn, db: Session = Depends(get_db)):
    animal = _get(db, Animal, animal_id)
    for key, value in body.model_dump().items():
        setattr(animal, key, value)
    db.commit()
    return animal


@router.delete("/animals/{animal_id}", status_code=204)
def delete_animal(animal_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, Animal, animal_id))
    db.commit()


# ------------------------------------------------------------------ Chargen


def _next_number(db: Session) -> int:
    """höchste Nummer + 1, mindestens die eingestellte Startnummer"""
    start = db.get(Setting, "batch_start")
    highest = db.scalar(select(func.max(Batch.number))) or 0
    return max(highest + 1, start.value if start is not None and start.value else 1)


def _commit_batch(db: Session, number: int) -> None:
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(409, f"Charge #{number} gibt es schon") from e


@router.get("/batches", response_model=list[BatchOut])
def list_batches(db: Session = Depends(get_db)):
    return db.scalars(select(Batch).order_by(Batch.number.desc())).all()


@router.get("/batches/next-number", response_model=NextNumber)
def next_number(db: Session = Depends(get_db)):
    return NextNumber(number=_next_number(db))


@router.post("/batches", response_model=BatchOut, status_code=201)
def create_batch(body: BatchIn, db: Session = Depends(get_db)):
    number = body.number or _next_number(db)
    batch = Batch(number=number, produced_on=body.produced_on, note=body.note)
    db.add(batch)
    _commit_batch(db, number)
    return batch


@router.put("/batches/{batch_id}", response_model=BatchOut)
def update_batch(batch_id: int, body: BatchIn, db: Session = Depends(get_db)):
    batch = _get(db, Batch, batch_id)
    number = body.number or batch.number
    batch.number, batch.produced_on, batch.note = number, body.produced_on, body.note
    _commit_batch(db, number)
    return batch


@router.delete("/batches/{batch_id}", status_code=204)
def delete_batch(batch_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, Batch, batch_id))
    db.commit()


# ------------------------------------------------------------------ Lagerorte


def _check_name(db: Session, name: str, own_id: int | None = None) -> None:
    for loc in db.scalars(select(Location)):
        if loc.id != own_id and loc.name.casefold() == name.casefold():
            raise HTTPException(409, f"„{name}“ gibt es schon")


@router.get("/locations", response_model=list[LocationOut])
def list_locations(db: Session = Depends(get_db)):
    return db.scalars(select(Location).order_by(Location.external, Location.sort, Location.id)).all()


@router.post("/locations", response_model=LocationOut, status_code=201)
def create_location(body: LocationIn, db: Session = Depends(get_db)):
    _check_name(db, body.name)
    sort = (db.scalar(select(func.max(Location.sort))) or 0) + 10
    loc = Location(**body.model_dump(), sort=sort)
    db.add(loc)
    db.commit()
    return loc


@router.post("/locations/reorder", status_code=204)
def reorder_locations(body: IdsIn, db: Session = Depends(get_db)):
    for pos, loc_id in enumerate(body.ids):
        _get(db, Location, loc_id).sort = pos * 10
    db.commit()


@router.put("/locations/{location_id}", response_model=LocationOut)
def update_location(location_id: int, body: LocationIn, db: Session = Depends(get_db)):
    loc = _get(db, Location, location_id)
    if body.external != loc.external:
        raise HTTPException(422, "Lagerort und externer Empfänger lassen sich nicht umwandeln")
    _check_name(db, body.name, loc.id)
    for key, value in body.model_dump().items():
        setattr(loc, key, value)
    db.commit()
    return loc


@router.delete("/locations/{location_id}", status_code=204)
def delete_location(location_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, Location, location_id))
    db.commit()
