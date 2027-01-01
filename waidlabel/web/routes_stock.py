"""Lagerverwaltung: erlegte Stücke (Strecke), Wurst-Chargen, Lagerorte, Bestand."""

import secrets
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Path
from fastapi.responses import FileResponse
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import photos
from ..access import WRITE, Access, Spot
from ..auth import Login
from ..db import get_db
from ..models import Animal, AnimalPhoto, Batch, Location, Setting, StockItem, StockMove, StockPlacement, Store, StoreShare, User
from ..schemas import (
    AnimalIn, AnimalOut, BatchIn, BatchOut, CodesIn, CodesOut, IdsIn, InventoryIn, InventoryOut, LocationIn, LocationOut,
    Member, MoveIn, NewLocation, NextNumber, PhotoIn, PhotoOut, PhotoPatch, PlacementOut, ShareIn, StockBookIn, StockBookOut,
    StockItemDetail, StockItemIn, StockItemOut, StockMoveOut, StoreIn, StoreOut, TakeIn,
)
from .routes_history import add_job
from .safejson import SafeRoute
from .security import current_login, get_access

router = APIRouter(route_class=SafeRoute, prefix="/api", tags=["Lager"])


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


def _animal_out(access: Access, animal: Animal) -> AnimalOut | None:
    """Stück, wie es dieser Benutzer sehen darf; None = privat"""
    mine = animal.created_by == access.login.user_id
    if animal.private and not mine:
        return None
    out = AnimalOut.model_validate(animal)
    creator = access.owners.get(animal.created_by or "")
    out.creator, out.mine = creator.display_name if creator else "", mine
    out.can_edit = access.may_edit(animal.created_by)
    if not mine:
        out.photos = [p for p in out.photos if not p.private]
        if animal.place_private:
            out.place, out.lat, out.lon = "", None, None
    return out


def _animal(access: Access, animal_id: int, edit: bool = False) -> Animal:
    animal = _get(access.db, Animal, animal_id)
    if animal.private and animal.created_by != access.login.user_id:
        raise HTTPException(404, "Eintrag nicht gefunden")
    if edit and not access.may_edit(animal.created_by):
        raise HTTPException(403, "Bearbeiten dürfen nur der Erfasser und Administratoren")
    return animal


@router.get("/animals", response_model=list[AnimalOut])
def list_animals(access: Access = Depends(get_access)):
    animals = access.db.scalars(select(Animal).order_by(Animal.harvested_on.desc(), Animal.id.desc()))
    return [out for a in animals if (out := _animal_out(access, a))]


@router.post("/animals", response_model=AnimalOut, status_code=201)
def create_animal(body: AnimalIn, access: Access = Depends(get_access)):
    animal = Animal(**body.model_dump(), created_by=access.login.user_id)
    access.db.add(animal)
    access.db.commit()
    return _animal_out(access, animal)


@router.put("/animals/{animal_id}", response_model=AnimalOut)
def update_animal(animal_id: int, body: AnimalIn, access: Access = Depends(get_access)):
    animal = _animal(access, animal_id, edit=True)
    keep: set[str] = set()
    if animal.created_by != access.login.user_id:
        # Administratoren sehen einen privaten Ort nicht und dürfen ihn deshalb auch nicht überschreiben
        keep = {"private", "place_private"} | ({"place", "lat", "lon"} if animal.place_private else set())
    for key, value in body.model_dump(exclude=keep).items():
        setattr(animal, key, value)
    access.db.commit()
    return _animal_out(access, animal)


@router.delete("/animals/{animal_id}", status_code=204)
def delete_animal(animal_id: int, access: Access = Depends(get_access)):
    animal, db = _animal(access, animal_id, edit=True), access.db
    _block_if_used(db, StockItem.animal_id, animal_id, "Das erlegte Stück")
    names = [p.name for p in animal.photos]
    db.delete(animal)
    db.commit()
    for name in names:
        photos.discard(name)


MAX_PHOTOS = 30


@router.post("/animals/{animal_id}/photos", response_model=PhotoOut, status_code=201)
def add_photo(animal_id: int, body: PhotoIn, access: Access = Depends(get_access)):
    _animal(access, animal_id, edit=True)
    try:
        image, thumb = photos.decode_jpeg(body.image), photos.decode_jpeg(body.thumb)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    if access.db.scalar(select(func.count()).select_from(AnimalPhoto).where(AnimalPhoto.animal_id == animal_id)) >= MAX_PHOTOS:
        raise HTTPException(409, f"Höchstens {MAX_PHOTOS} Fotos je Stück")
    if not photos.has_space():
        raise HTTPException(507, "Auf dem Server ist kaum noch Speicherplatz frei")
    photo = AnimalPhoto(animal_id=animal_id, name=photos.save(image, thumb), private=body.private)
    access.db.add(photo)
    access.db.commit()
    return photo


def _photo(access: Access, photo: AnimalPhoto | None, edit: bool = False) -> AnimalPhoto:
    """404 auch bei privaten: dass es sie gibt, geht niemanden etwas an"""
    if photo is not None:
        animal = _animal(access, photo.animal_id, edit)
        if not photo.private or animal.created_by == access.login.user_id:
            return photo
    raise HTTPException(404, "Foto nicht gefunden")


@router.patch("/photos/{photo_id}", response_model=PhotoOut)
def update_photo(photo_id: int, body: PhotoPatch, access: Access = Depends(get_access)):
    photo = _photo(access, access.db.get(AnimalPhoto, photo_id), edit=True)
    if access.db.get(Animal, photo.animal_id).created_by != access.login.user_id:
        raise HTTPException(403, "Das darf nur der Erfasser")
    photo.private = body.private
    access.db.commit()
    return photo


@router.delete("/photos/{photo_id}", status_code=204)
def delete_photo(photo_id: int, access: Access = Depends(get_access)):
    photo = _photo(access, access.db.get(AnimalPhoto, photo_id), edit=True)
    name = photo.name
    access.db.delete(photo)
    access.db.commit()
    photos.discard(name)


@router.get("/photos/{name}.jpg", response_class=FileResponse)
def get_photo(name: str = Path(pattern=r"^[0-9a-f]{32}$"), thumb: bool = False, access: Access = Depends(get_access)):
    _photo(access, access.db.scalar(select(AnimalPhoto).where(AnimalPhoto.name == name)))
    path = photos.photo_path(name, thumb)
    if not path.is_file():
        raise HTTPException(404, "Foto nicht gefunden")
    # Dateien ändern sich nie; nach einem Tag neu fragen, falls das Foto inzwischen privat ist
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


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


def _batch_out(access: Access, batch: Batch) -> BatchOut:
    out = BatchOut.model_validate(batch)
    out.can_edit = access.may_edit(batch.created_by)
    return out


def _batch(access: Access, batch_id: int) -> Batch:
    """zum Bearbeiten"""
    batch = _get(access.db, Batch, batch_id)
    if not access.may_edit(batch.created_by):
        raise HTTPException(403, "Bearbeiten dürfen nur der Erfasser und Administratoren")
    return batch


@router.get("/batches", response_model=list[BatchOut])
def list_batches(access: Access = Depends(get_access)):
    return [_batch_out(access, b) for b in access.db.scalars(select(Batch).order_by(Batch.number.desc()))]


@router.get("/batches/next-number", response_model=NextNumber)
def next_number(db: Session = Depends(get_db)):
    return NextNumber(number=_next_number(db))


@router.post("/batches", response_model=BatchOut, status_code=201)
def create_batch(body: BatchIn, access: Access = Depends(get_access)):
    db = access.db
    number = body.number or _next_number(db)
    batch = Batch(number=number, produced_on=body.produced_on, note=body.note, created_by=access.login.user_id)
    db.add(batch)
    _commit_batch(db, number)
    return _batch_out(access, batch)


@router.put("/batches/{batch_id}", response_model=BatchOut)
def update_batch(batch_id: int, body: BatchIn, access: Access = Depends(get_access)):
    db, batch = access.db, _batch(access, batch_id)
    number = body.number or batch.number
    batch.number, batch.produced_on, batch.note = number, body.produced_on, body.note
    _commit_batch(db, number)
    return _batch_out(access, batch)


@router.delete("/batches/{batch_id}", status_code=204)
def delete_batch(batch_id: int, access: Access = Depends(get_access)):
    db, batch = access.db, _batch(access, batch_id)
    _block_if_used(db, StockItem.batch_id, batch_id, f"Charge #{batch.number}")
    db.delete(batch)
    db.commit()


# ------------------------------------------------------------------ Lager und Freigaben


def _own_store(access: Access, store_id: int) -> Store:
    if access.levels.get(store_id) != "own":
        raise HTTPException(404, "Lager nicht gefunden")
    return access.stores[store_id]


def _store_out(access: Access, store: Store) -> StoreOut:
    owner, level = access.owners.get(store.owner_id or ""), access.levels[store.id]
    out = StoreOut(id=store.id, name=store.name, owner=owner.display_name if owner else "", main=store.main, level=level)
    if level == "own":
        out.share_all = store.share_all
        out.shares = [ShareIn.model_validate(s) for s in store.shares]
    return out


def _save_store(db: Session, store: Store, body: StoreIn) -> None:
    store.name, store.share_all = body.name, body.share_all
    levels = {s.user_id: s.level for s in body.shares if s.user_id != store.owner_id}
    known = set(db.scalars(select(User.id).where(User.id.in_(levels))))
    if known != set(levels):
        raise HTTPException(422, "Benutzer gibt es nicht mehr")
    store.shares[:] = [s for s in store.shares if s.user_id in levels]
    for share in store.shares:
        share.level = levels.pop(share.user_id)
    store.shares.extend(StoreShare(user_id=user_id, level=level) for user_id, level in levels.items())


@router.get("/members", response_model=list[Member])
def list_members(db: Session = Depends(get_db)):
    """Alle Benutzer, zum Freigeben"""
    return db.scalars(select(User).where(User.active.is_(True)).order_by(User.display_name)).all()


@router.get("/stores", response_model=list[StoreOut])
def list_stores(access: Access = Depends(get_access)):
    """Eigene, freigegebene und solche, an die man etwas übergeben kann; eigene zuerst"""
    order = ("own", "take", "view", "give")
    stores = [_store_out(access, access.stores[i]) for i in access.levels]
    return sorted(stores, key=lambda s: (order.index(s.level), not s.main, s.name.casefold()))


@router.post("/stores", response_model=StoreOut, status_code=201)
def create_store(body: StoreIn, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    """Weiteres Lager, z. B. die gemeinsame Wildkammer"""
    Access(db, login)
    store = Store(name=body.name, owner_id=login.user_id, main=False)
    db.add(store)
    db.flush()
    _save_store(db, store, body)
    db.commit()
    return _store_out(Access(db, login), store)


@router.put("/stores/{store_id}", response_model=StoreOut)
def update_store(store_id: int, body: StoreIn, access: Access = Depends(get_access)):
    store = _own_store(access, store_id)
    _save_store(access.db, store, body)
    access.db.commit()
    return _store_out(access, store)


@router.delete("/stores/{store_id}", status_code=204)
def delete_store(store_id: int, access: Access = Depends(get_access)):
    store, db = _own_store(access, store_id), access.db
    if store.main:
        raise HTTPException(409, "Das eigene Hauptlager lässt sich nicht löschen")
    _block_if_used(db, StockPlacement.store_id, store_id, f"„{store.name}“")
    db.execute(delete(Location).where(Location.store_id == store_id))
    db.delete(store)
    db.commit()


# ------------------------------------------------------------------ Lagerorte


def _check_name(db: Session, store_id: int, name: str, own_id: int | None = None) -> None:
    for loc in db.scalars(select(Location).where(Location.store_id == store_id)):
        if loc.id != own_id and loc.name.casefold() == name.casefold():
            raise HTTPException(409, f"„{name}“ gibt es schon")


def _own_location(access: Access, location_id: int) -> Location:
    loc = access.db.get(Location, location_id)
    if loc is None or access.levels.get(loc.store_id) != "own":
        raise HTTPException(404, "Eintrag nicht gefunden")
    return loc


def _owner(access: Access, store: Store) -> str:
    owner = access.owners.get(store.owner_id or "")
    return owner.display_name if owner else ""


def _location_out(access: Access, loc: Location) -> LocationOut:
    return LocationOut(
        id=loc.id, store_id=loc.store_id, level=access.levels[loc.store_id], name=loc.name, external=loc.external,
        store_name="" if loc.store_id == access.main_id else access.stores[loc.store_id].name,
        can_put=access.can_write(loc.store_id), owner=_owner(access, access.stores[loc.store_id]),
        max_age_days=loc.max_age_days, sort=loc.sort, active=loc.active,
    )


@router.get("/locations", response_model=list[LocationOut])
def list_locations(access: Access = Depends(get_access)):
    """Alle Plätze, an denen für diesen Benutzer etwas liegen kann: Lagerorte der eigenen und freigegebenen Lager,
    dazu je fremdem oder weiterem Lager ein Platz „nicht eingelagert“ mit negativer Nummer."""
    stmt = select(Location).where(Location.store_id.in_(access.readable)).order_by(Location.external, Location.sort, Location.id)
    return [_location_out(access, loc) for loc in access.db.scalars(stmt)] + [
        LocationOut(
            id=-i, store_id=i, store_name=access.stores[i].name, level=level, name="nicht eingelagert", external=False,
            owner=_owner(access, access.stores[i]),
            can_put=_may_put(access, Spot(access.stores[i], None)), max_age_days=None, sort=0, active=True,
        )
        for i, level in access.levels.items() if i != access.main_id
    ]


@router.post("/locations", response_model=LocationOut, status_code=201)
def create_location(body: NewLocation, access: Access = Depends(get_access)):
    store, db = _own_store(access, body.store_id or access.main_id), access.db
    _check_name(db, store.id, body.name)
    sort = (db.scalar(select(func.max(Location.sort)).where(Location.store_id == store.id)) or 0) + 10
    loc = Location(**body.model_dump(exclude={"store_id"}), store_id=store.id, sort=sort)
    db.add(loc)
    db.commit()
    return _location_out(access, loc)


@router.post("/locations/reorder", status_code=204)
def reorder_locations(body: IdsIn, access: Access = Depends(get_access)):
    for pos, loc_id in enumerate(body.ids):
        _own_location(access, loc_id).sort = pos * 10
    access.db.commit()


@router.put("/locations/{location_id}", response_model=LocationOut)
def update_location(location_id: int, body: LocationIn, access: Access = Depends(get_access)):
    loc = _own_location(access, location_id)
    if body.external != loc.external:
        raise HTTPException(422, "Lagerort und externer Empfänger lassen sich nicht umwandeln")
    _check_name(access.db, loc.store_id, body.name, loc.id)
    for key, value in body.model_dump().items():
        setattr(loc, key, value)
    access.db.commit()
    return _location_out(access, loc)


@router.delete("/locations/{location_id}", status_code=204)
def delete_location(location_id: int, access: Access = Depends(get_access)):
    loc, db = _own_location(access, location_id), access.db
    _block_if_used(db, StockPlacement.location_id, location_id, f"„{loc.name}“")
    db.delete(loc)
    db.commit()


# ------------------------------------------------------------------ Bestand

# ohne verwechselbare Zeichen (0/O, 1/I/L)
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
# steht in Vorschauen auf dem Label, wird nie vergeben
SAMPLE_CODE = "MUSTER"


def _visible(access: Access):
    """Bedingung: liegt in einem einsehbaren Lager, lag einmal dort oder wurde selbst eingebucht"""
    ids = access.readable
    return or_(
        StockItem.created_by == access.login.user_id,
        StockItem.placements.any(StockPlacement.store_id.in_(ids)),
        StockItem.moves.any(or_(StockMove.from_store.in_(ids), StockMove.to_store.in_(ids))),
    )


def _item(access: Access, code: str) -> StockItem:
    code = code.strip().upper()
    item = access.db.scalar(select(StockItem).where(StockItem.code == code))
    if item is None:
        raise HTTPException(404, f"Code {code} ist nicht im Lager bekannt")
    if access.db.scalar(select(StockItem.id).where(StockItem.id == item.id, _visible(access))) is None:
        raise HTTPException(403, f"Die Packung {code} liegt in einem Lager, das nicht für dich freigegeben ist")
    return item


def _spot(access: Access, spot: int | None) -> Spot:
    found = access.find(spot)
    if found is None:
        raise HTTPException(422, "Lagerort gibt es nicht mehr")
    return found


def _source(access: Access, spot: int | None) -> Spot:
    src = _spot(access, spot)
    if not access.can_write(src.store.id):
        raise HTTPException(403, f"Aus „{src.store.name}“ darfst du nichts entnehmen")
    return src


def _may_put(access: Access, dst: Spot) -> bool:
    """Einlagern mit Schreibrecht an jeden Ort; an andere übergeben geht immer, den Ort wählt dann der Empfänger"""
    return access.can_write(dst.store.id) or (dst.location is None and dst.store.main)


def _target(access: Access, spot: int | None) -> Spot:
    dst = _spot(access, spot)
    if not _may_put(access, dst):
        raise HTTPException(403, f"In „{dst.store.name}“ darfst du nichts einlagern")
    return dst


def _at(item: StockItem, spot: Spot) -> StockPlacement | None:
    return next((p for p in item.placements if (p.store_id, p.location_id) == (spot.store.id, spot.location_id)), None)


def _put(item: StockItem, spot: Spot, quantity: int, since: str) -> None:
    """Menge an einem Ort dazulegen; das ältere Datum zählt"""
    p = _at(item, spot)
    if p is None:
        item.placements.append(
            StockPlacement(store_id=spot.store.id, location_id=spot.location_id, quantity=quantity, since=since)
        )
    else:
        p.quantity += quantity
        p.since = min(p.since, since)


def _take(item: StockItem, spot: Spot, quantity: int) -> str:
    """Menge an einem Ort wegnehmen, gibt dessen „liegt seit“ zurück"""
    p = _at(item, spot)
    if p is None or p.quantity < quantity:
        raise HTTPException(409, f"Dort sind nur noch {p.quantity if p else 0} Packungen")
    p.quantity -= quantity
    if p.quantity == 0:
        item.placements.remove(p)
    return p.since


def _log(
    access: Access, item: StockItem, action: str, quantity: int, src: Spot | None, dst: Spot | None, since: str,
    from_name: str = "", to_name: str = "",
) -> None:
    item.moves.append(StockMove(
        action=action, quantity=quantity, since=since,
        from_id=src.location_id if src else None, to_id=dst.location_id if dst else None,
        from_name=src.location.name if src and src.location else from_name,
        to_name=dst.location.name if dst and dst.location else to_name,
        from_store=src.store.id if src else None, to_store=dst.store.id if dst else None,
        by_id=access.login.user_id, by_name=access.user.display_name,
    ))


def _given_by(access: Access, item: StockItem, p: StockPlacement) -> str:
    """Wer es zuletzt in mein Hauptlager gegeben hat, solange es dort nicht eingelagert ist"""
    if p.store_id != access.main_id or p.location_id is not None:
        return ""
    last = next((m for m in item.moves if m.to_store == p.store_id and m.to_id is None), None)
    return last.by_name if last and last.by_id and last.by_id != access.login.user_id else ""


def _item_out(access: Access, item: StockItem) -> StockItemOut:
    levels = [access.levels.get(p.store_id) for p in item.placements]
    mine = item.created_by == access.login.user_id
    return StockItemOut(
        id=item.id, code=item.code, kind=item.kind, title=item.title, data=item.data, produced_on=item.produced_on,
        animal=_animal_out(access, item.animal) if item.animal else None,
        batch=_batch_out(access, item.batch) if item.batch else None,
        placements=[
            PlacementOut(
                location_id=access.spot_id(p.store_id, p.location_id), quantity=p.quantity, since=p.since,
                given_by=_given_by(access, item, p),
            )
            for p in item.placements if p.store_id in access.readable
        ],
        elsewhere=sum(p.quantity for p in item.placements if p.store_id not in access.readable),
        can_delete=all(level in WRITE for level in levels) and (mine or (bool(levels) and set(levels) == {"own"})),
    )


def _side(access: Access, store_id: int | None, name: str) -> str:
    """Ort in einer Buchung: im eigenen Lager nur der Ort, sonst mit Lager, bei fremden ohne den Ort"""
    if store_id is None or store_id == access.main_id:
        return name
    store = access.stores.get(store_id)
    if store is None or store_id not in access.readable:
        if store is None:
            return "gelöschtes Lager"
        return (store.main and _owner(access, store)) or store.name
    return f"{store.name}: {name or 'nicht eingelagert'}"


def _may_undo(access: Access, move: StockMove) -> bool:
    if move.action not in ("take", "move") or not access.can_write(move.from_store):
        return False
    # Übergebenes kann auch der zurückholen, der es übergeben hat
    return move.action == "take" or access.can_write(move.to_store) or move.by_id == access.login.user_id


def _detail(access: Access, item: StockItem) -> StockItemDetail:
    access.db.refresh(item)
    moves = [
        StockMoveOut(
            id=m.id, action=m.action, quantity=m.quantity, by_name=m.by_name, created_at=m.created_at,
            from_name=_side(access, m.from_store, m.from_name), to_name=_side(access, m.to_store, m.to_name),
            can_undo=_may_undo(access, m),
        )
        for m in item.moves if {m.from_store, m.to_store} & access.readable
    ]
    return StockItemDetail(**_item_out(access, item).model_dump(), moves=moves)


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
def list_stock(batch_id: int | None = None, include_empty: bool = False, access: Access = Depends(get_access)):
    """Bestand der eigenen und freigegebenen Lager, Ältestes zuerst; ohne `include_empty` nur, was noch da (nicht extern) ist."""
    stmt = select(StockItem).order_by(StockItem.produced_on, StockItem.id)
    if batch_id is not None:
        # alle Produkte der Charge: gleiche bekommen auch von verschiedenen Benutzern denselben Code
        stmt = stmt.where(StockItem.batch_id == batch_id)
    else:
        stmt = stmt.where(_visible(access))
    if not include_empty:
        external = select(Location.id).where(Location.external.is_(True))
        stmt = stmt.where(StockItem.placements.any(and_(
            StockPlacement.store_id.in_(access.readable),
            StockPlacement.location_id.is_(None) | StockPlacement.location_id.not_in(external),
        )))
    return [_item_out(access, i) for i in access.db.scalars(stmt)]


def _book(access: Access, body: StockItemIn) -> StockItem:
    db = access.db
    if body.kind == "meat":
        if body.batch_id is not None or sum(p.quantity for p in body.placements) != 1:
            raise HTTPException(422, "Wildfleisch: je Code genau eine Packung, ohne Charge")
        if body.animal_id is not None:
            _animal(access, body.animal_id)
    else:
        if body.animal_id is not None:
            raise HTTPException(422, "Wurst wird keinem erlegten Stück zugeordnet")
        if body.batch_id is not None:
            _get(db, Batch, body.batch_id)

    item = db.scalar(select(StockItem).where(StockItem.code == body.code))
    if item is None:
        item = StockItem(**body.model_dump(exclude={"placements"}), created_by=access.login.user_id)
        db.add(item)
    elif body.kind != "sausage" or item.kind != "sausage" or item.batch_id != body.batch_id:
        raise HTTPException(409, f"Code {body.code} ist schon vergeben")
    elif item.batch_id is None and item.created_by != access.login.user_id:
        raise HTTPException(409, f"Code {body.code} ist schon vergeben")
    # vorhandenes Wurst-Produkt derselben Charge: Menge kommt dazu
    for p in body.placements:
        dst = _target(access, p.location_id)
        _put(item, dst, p.quantity, body.produced_on)
        _log(access, item, "add", p.quantity, None, dst, body.produced_on)
    db.flush()
    return item


@router.post("/stock/book", response_model=StockBookOut, status_code=201)
def book(body: StockBookIn, access: Access = Depends(get_access)):
    items = [_book(access, i) for i in body.items]
    job = add_job(access.db, body.job, access.login) if body.job else None
    access.db.commit()
    return StockBookOut(items=[_item_out(access, i) for i in items], job=job)


@router.post("/stock/moves/{move_id}/undo", response_model=StockItemDetail)
def undo(move_id: int, access: Access = Depends(get_access)):
    """Entnahme oder Umlagerung zurücknehmen."""
    db = access.db
    move = _get(db, StockMove, move_id)
    if not {move.from_store, move.to_store} & access.readable:
        raise HTTPException(404, "Eintrag nicht gefunden")
    if move.action not in ("take", "move"):
        raise HTTPException(422, "Diese Buchung lässt sich nicht zurücknehmen")
    if not _may_undo(access, move):
        raise HTTPException(403, "Diese Buchung darfst du nicht zurücknehmen")
    item = _get(db, StockItem, move.item_id)
    src = _spot(access, move.from_id or access.spot_id(move.from_store, None))
    if move.action == "move":
        # der Platz beim Empfänger muss für den Zurückholenden nicht einsehbar sein
        store = access.stores.get(move.to_store or 0)
        if store is None:
            raise HTTPException(422, "Das Lager gibt es nicht mehr")
        _take(item, Spot(store, db.get(Location, move.to_id) if move.to_id else None), move.quantity)
    db.flush()
    _put(item, src, move.quantity, move.since)
    db.delete(move)
    db.commit()
    return _detail(access, item)


INVENTORY = "Inventur"


@router.post("/stock/inventory", response_model=InventoryOut)
def inventory(body: InventoryIn, access: Access = Depends(get_access)):
    """Bestand eines Lagerorts auf die gezählten Mengen setzen."""
    db, here = access.db, _source(access, body.location_id)
    if here.location is None:
        raise HTTPException(422, "Bitte einen Lagerort wählen")
    if here.external:
        raise HTTPException(422, "Bei externen Empfängern wird kein Bestand geführt")
    booked_here = db.scalars(select(StockItem).where(StockItem.placements.any(StockPlacement.location_id == here.location_id)))
    items = {i.code: i for i in booked_here}
    for code in body.counts:
        if code not in items:
            items[code] = _item(access, code)
    result = InventoryOut(missing=0, moved=0, added=0)
    today = date.today().isoformat()

    for code, item in items.items():
        counted = body.counts.get(code, 0)
        if item.kind == "meat" and counted > 1:
            raise HTTPException(422, f"Code {code} gehört zu genau einer Packung")
        booked = sum(p.quantity for p in item.placements if p.location_id == here.location_id)
        if counted < booked:
            diff = booked - counted
            since = _take(item, here, diff)
            _log(access, item, "take", diff, here, None, since, to_name=INVENTORY)
            result.missing += diff
        extra = counted - booked
        # zu viel: zuerst von anderen Orten umbuchen …
        for p in list(item.placements):
            if extra <= 0:
                break
            if (p.store_id, p.location_id) == (here.store.id, here.location_id):
                continue
            src = Spot(access.stores[p.store_id], db.get(Location, p.location_id) if p.location_id else None)
            if item.kind == "sausage":
                # … Wurst nicht von Externen und nicht aus anderen Lagern: Der Code ist nicht eindeutig
                if src.external or p.store_id != here.store.id:
                    continue
            elif not access.can_write(p.store_id):
                where = f"„{src.store.name}“" if p.store_id in access.levels else "einem anderen Lager"
                raise HTTPException(409, f"{item.title} ({code}) liegt laut Bestand in {where}")
            n = min(extra, p.quantity)
            since = _take(item, src, n)
            db.flush()
            _put(item, here, n, since if src.location is None else today)
            _log(access, item, "move", n, src, here, since)
            result.moved += n
            extra -= n
        # … der Rest war schon entnommen oder nie gebucht
        if extra > 0:
            _put(item, here, extra, item.produced_on)
            _log(access, item, "add", extra, None, here, item.produced_on, from_name=INVENTORY)
            result.added += extra
    db.commit()
    return result


@router.get("/stock/{code}", response_model=StockItemDetail)
def get_stock_item(code: str, access: Access = Depends(get_access)):
    return _detail(access, _item(access, code))


@router.post("/stock/{code}/take", response_model=StockItemDetail)
def take(code: str, body: TakeIn, access: Access = Depends(get_access)):
    item, src = _item(access, code), _source(access, body.location_id)
    if src.external:
        raise HTTPException(422, "Bei externen Empfängern wird kein Bestand geführt")
    since = _take(item, src, body.quantity)
    _log(access, item, "take", body.quantity, src, None, since)
    access.db.commit()
    return _detail(access, item)


@router.post("/stock/{code}/move", response_model=StockItemDetail)
def move(code: str, body: MoveIn, access: Access = Depends(get_access)):
    item = _item(access, code)
    if body.from_id == body.to_id:
        raise HTTPException(422, "Packung liegt schon dort")
    src, dst = _source(access, body.from_id), _target(access, body.to_id)
    if (src.store.id, src.location_id) == (dst.store.id, dst.location_id):
        raise HTTPException(422, "Packung liegt schon dort")
    since = _take(item, src, body.quantity)
    access.db.flush()
    # erstmaliges Einlagern zählt ab Produktion, Umlagern ab heute
    _put(item, dst, body.quantity, since if src.location is None else date.today().isoformat())
    _log(access, item, "move", body.quantity, src, dst, since)
    access.db.commit()
    return _detail(access, item)


@router.delete("/stock/{code}", status_code=204)
def delete_stock_item(code: str, access: Access = Depends(get_access)):
    """Falsch eingebuchten Eintrag samt Buchungen löschen."""
    item = _item(access, code)
    if not _item_out(access, item).can_delete:
        raise HTTPException(403, "Löschen darf nur, wer die Packung eingebucht hat, solange sie nicht bei anderen liegt")
    access.db.delete(item)
    access.db.commit()
