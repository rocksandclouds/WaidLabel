"""Lagerverwaltung: erlegte Stücke (Strecke), Wurst-Chargen, Lagerorte, Bestand."""

import secrets
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Path
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import photos
from ..db import get_db
from ..models import Animal, AnimalPhoto, Batch, Location, Setting, StockItem, StockMove, StockPlacement
from ..schemas import (
    AnimalIn, AnimalOut, BatchIn, BatchOut, CodesIn, CodesOut, IdsIn, InventoryIn, InventoryOut, LocationIn, LocationOut, MoveIn, NextNumber,
    PhotoIn, PhotoOut, StockBookIn, StockBookOut, StockItemDetail, StockItemIn, StockItemOut, TakeIn,
)
from .routes_history import add_job

router = APIRouter(prefix="/api", tags=["Lager"])


def _get(db: Session, model, item_id: int):
    item = db.get(model, item_id)
    if item is None:
        raise HTTPException(404, "Eintrag nicht gefunden")
    return item


def _block_if_used(db: Session, column, item_id: int, what: str) -> None:
    count = db.scalar(select(func.count()).where(column == item_id)) or 0
    if count:
        raise HTTPException(409, f"{what} wird noch von {count} Lager-Eintrag/Einträgen verwendet")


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
    animal = _get(db, Animal, animal_id)
    _block_if_used(db, StockItem.animal_id, animal_id, "Das erlegte Stück")
    names = [p.name for p in animal.photos]
    db.delete(animal)
    db.commit()
    for name in names:
        photos.discard(name)


@router.post("/animals/{animal_id}/photos", response_model=PhotoOut, status_code=201)
def add_photo(animal_id: int, body: PhotoIn, db: Session = Depends(get_db)):
    _get(db, Animal, animal_id)
    try:
        image, thumb = photos.decode_jpeg(body.image), photos.decode_jpeg(body.thumb)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    photo = AnimalPhoto(animal_id=animal_id, name=photos.save(image, thumb))
    db.add(photo)
    db.commit()
    return photo


@router.delete("/photos/{photo_id}", status_code=204)
def delete_photo(photo_id: int, db: Session = Depends(get_db)):
    photo = _get(db, AnimalPhoto, photo_id)
    name = photo.name
    db.delete(photo)
    db.commit()
    photos.discard(name)


@router.get("/photos/{name}.jpg", response_class=FileResponse)
def get_photo(name: str = Path(pattern=r"^[0-9a-f]{32}$"), thumb: bool = False):
    path = photos.photo_path(name, thumb)
    if not path.is_file():
        raise HTTPException(404, "Foto nicht gefunden")
    # Dateien ändern sich nie
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=31536000, immutable"})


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
    batch = _get(db, Batch, batch_id)
    _block_if_used(db, StockItem.batch_id, batch_id, f"Charge #{batch.number}")
    db.delete(batch)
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
    loc = _get(db, Location, location_id)
    _block_if_used(db, StockPlacement.location_id, location_id, f"„{loc.name}“")
    db.delete(loc)
    db.commit()


# ------------------------------------------------------------------ Bestand

# ohne verwechselbare Zeichen (0/O, 1/I/L)
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
# steht in Vorschauen auf dem Label, wird nie vergeben
SAMPLE_CODE = "MUSTER"


def _item(db: Session, code: str) -> StockItem:
    item = db.scalar(select(StockItem).where(StockItem.code == code.strip().upper()))
    if item is None:
        raise HTTPException(404, f"Code {code.strip().upper()} ist nicht im Lager bekannt")
    return item


def _location(db: Session, location_id: int | None) -> Location | None:
    if location_id is None:
        return None
    loc = db.get(Location, location_id)
    if loc is None:
        raise HTTPException(422, "Lagerort gibt es nicht mehr")
    return loc


def _put(item: StockItem, location_id: int | None, quantity: int, since: str) -> None:
    """Menge an einem Ort dazulegen; das ältere Datum zählt"""
    for p in item.placements:
        if p.location_id == location_id:
            p.quantity += quantity
            p.since = min(p.since, since)
            return
    item.placements.append(StockPlacement(location_id=location_id, quantity=quantity, since=since))


def _take(item: StockItem, location_id: int | None, quantity: int) -> str:
    """Menge an einem Ort wegnehmen, gibt dessen „liegt seit“ zurück"""
    p = next((p for p in item.placements if p.location_id == location_id), None)
    if p is None or p.quantity < quantity:
        raise HTTPException(409, f"Dort sind nur noch {p.quantity if p else 0} Packungen")
    p.quantity -= quantity
    if p.quantity == 0:
        item.placements.remove(p)
    return p.since


def _log(item: StockItem, action: str, quantity: int, src: Location | None, dst: Location | None, since: str) -> None:
    item.moves.append(StockMove(
        action=action, quantity=quantity, since=since,
        from_id=src.id if src else None, to_id=dst.id if dst else None,
        from_name=src.name if src else "", to_name=dst.name if dst else "",
    ))


@router.post("/stock/codes", response_model=CodesOut)
def new_codes(body: CodesIn, db: Session = Depends(get_db)):
    """Freie Codes vorschlagen (vor dem Druck; vergeben sind sie erst mit dem Einbuchen)."""
    codes: set[str] = set()
    while len(codes) < body.count:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        if code != SAMPLE_CODE and db.scalar(select(StockItem.id).where(StockItem.code == code)) is None:
            codes.add(code)
    return CodesOut(codes=list(codes))


@router.get("/stock", response_model=list[StockItemOut])
def list_stock(batch_id: int | None = None, include_empty: bool = False, db: Session = Depends(get_db)):
    """Bestand, Ältestes zuerst; ohne `include_empty` nur, was noch da (nicht extern) ist."""
    stmt = select(StockItem).order_by(StockItem.produced_on, StockItem.id)
    if batch_id is not None:
        stmt = stmt.where(StockItem.batch_id == batch_id)
    if not include_empty:
        external = select(Location.id).where(Location.external.is_(True))
        stmt = stmt.where(StockItem.placements.any(
            StockPlacement.location_id.is_(None) | StockPlacement.location_id.not_in(external)
        ))
    return db.scalars(stmt).all()


def _book(db: Session, body: StockItemIn) -> StockItem:
    if body.kind == "meat":
        if body.batch_id is not None or sum(p.quantity for p in body.placements) != 1:
            raise HTTPException(422, "Wildfleisch: je Code genau eine Packung, ohne Charge")
        if body.animal_id is not None:
            _get(db, Animal, body.animal_id)
    else:
        if body.animal_id is not None:
            raise HTTPException(422, "Wurst wird keinem erlegten Stück zugeordnet")
        if body.batch_id is not None:
            _get(db, Batch, body.batch_id)

    item = db.scalar(select(StockItem).where(StockItem.code == body.code))
    if item is None:
        item = StockItem(**body.model_dump(exclude={"placements"}))
        db.add(item)
    elif body.kind != "sausage" or item.kind != "sausage" or item.batch_id != body.batch_id:
        raise HTTPException(409, f"Code {body.code} ist schon vergeben")
    # vorhandenes Wurst-Produkt derselben Charge: Menge kommt dazu
    for p in body.placements:
        loc = _location(db, p.location_id)
        _put(item, p.location_id, p.quantity, body.produced_on)
        _log(item, "add", p.quantity, None, loc, body.produced_on)
    db.flush()
    return item


@router.post("/stock/book", response_model=StockBookOut, status_code=201)
def book(body: StockBookIn, db: Session = Depends(get_db)):
    items = [_book(db, i) for i in body.items]
    job = add_job(db, body.job) if body.job else None
    db.commit()
    return StockBookOut(items=items, job=job)


@router.post("/stock/moves/{move_id}/undo", response_model=StockItemDetail)
def undo(move_id: int, db: Session = Depends(get_db)):
    """Entnahme oder Umlagerung zurücknehmen."""
    move = _get(db, StockMove, move_id)
    if move.action not in ("take", "move"):
        raise HTTPException(422, "Diese Buchung lässt sich nicht zurücknehmen")
    item = _get(db, StockItem, move.item_id)
    _location(db, move.from_id)
    if move.action == "move":
        _take(item, move.to_id, move.quantity)
    db.flush()
    _put(item, move.from_id, move.quantity, move.since)
    db.delete(move)
    db.commit()
    db.refresh(item)
    return item


INVENTORY = "Inventur"


@router.post("/stock/inventory", response_model=InventoryOut)
def inventory(body: InventoryIn, db: Session = Depends(get_db)):
    """Bestand eines Lagerorts auf die gezählten Mengen setzen."""
    loc = _location(db, body.location_id)
    if loc.external:
        raise HTTPException(422, "Bei externen Empfängern wird kein Bestand geführt")
    here = db.scalars(select(StockItem).where(StockItem.placements.any(StockPlacement.location_id == loc.id))).all()
    items = {i.code: i for i in here}
    for code in body.counts:
        items.setdefault(code, _item(db, code))
    result = InventoryOut(missing=0, moved=0, added=0)
    today = date.today().isoformat()

    for code, item in items.items():
        counted = body.counts.get(code, 0)
        if item.kind == "meat" and counted > 1:
            raise HTTPException(422, f"Code {code} gehört zu genau einer Packung")
        booked = sum(p.quantity for p in item.placements if p.location_id == loc.id)
        if counted < booked:
            diff = booked - counted
            since = _take(item, loc.id, diff)
            _log(item, "take", diff, loc, None, since)
            item.moves[-1].to_name = INVENTORY
            result.missing += diff
        extra = counted - booked
        # zu viel: zuerst von anderen Orten umbuchen (Wurst nicht von Externen, der Code ist nicht eindeutig) …
        for p in list(item.placements):
            src = _location(db, p.location_id)
            if extra <= 0:
                break
            if p.location_id == loc.id or (src is not None and src.external and item.kind == "sausage"):
                continue
            n = min(extra, p.quantity)
            since = _take(item, p.location_id, n)
            db.flush()
            _put(item, loc.id, n, since if src is None else today)
            _log(item, "move", n, src, loc, since)
            result.moved += n
            extra -= n
        # … der Rest war schon entnommen oder nie gebucht
        if extra > 0:
            _put(item, loc.id, extra, item.produced_on)
            _log(item, "add", extra, None, loc, item.produced_on)
            item.moves[-1].from_name = INVENTORY
            result.added += extra
    db.commit()
    return result


@router.get("/stock/{code}", response_model=StockItemDetail)
def get_stock_item(code: str, db: Session = Depends(get_db)):
    return _item(db, code)


@router.post("/stock/{code}/take", response_model=StockItemDetail)
def take(code: str, body: TakeIn, db: Session = Depends(get_db)):
    item = _item(db, code)
    loc = _location(db, body.location_id)
    if loc is not None and loc.external:
        raise HTTPException(422, "Bei externen Empfängern wird kein Bestand geführt")
    since = _take(item, body.location_id, body.quantity)
    _log(item, "take", body.quantity, loc, None, since)
    db.commit()
    db.refresh(item)
    return item


@router.post("/stock/{code}/move", response_model=StockItemDetail)
def move(code: str, body: MoveIn, db: Session = Depends(get_db)):
    item = _item(db, code)
    if body.from_id == body.to_id:
        raise HTTPException(422, "Packung liegt schon dort")
    src, dst = _location(db, body.from_id), _location(db, body.to_id)
    since = _take(item, body.from_id, body.quantity)
    db.flush()
    # erstmaliges Einlagern zählt ab Produktion, Umlagern ab heute
    _put(item, body.to_id, body.quantity, since if src is None else date.today().isoformat())
    _log(item, "move", body.quantity, src, dst, since)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/stock/{code}", status_code=204)
def delete_stock_item(code: str, db: Session = Depends(get_db)):
    """Falsch eingebuchten Eintrag samt Buchungen löschen."""
    db.delete(_item(db, code))
    db.commit()
