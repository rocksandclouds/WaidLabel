"""Wer darf was: Lager und Freigaben, Besitz der vorhandenen Daten.

Stufen je Lager: `own` (Besitzer: auch Orte und Freigaben), `take` (entnehmen, einlagern, zählen), `view` (ansehen),
`give` (nicht einsehbar, man kann dem Besitzer aber etwas übergeben), sonst kein Zugriff.

Nach außen hat jeder Platz **eine** Nummer (`spot`): Lagerort-ID, `None` = im eigenen Hauptlager nicht eingelagert,
negativ = im Lager mit dieser ID nicht eingelagert.
"""

import threading
from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .auth import Login
from .models import Animal, Batch, Location, PrintJob, Setting, StockItem, StockPlacement, Store, User, UserSetting

# je Benutzer statt zentral
PERSONAL = ("business_fields", "print_defaults")

READ = ("own", "take", "view")
WRITE = ("own", "take")


def claim(db: Session, user: User) -> None:
    """Daten ohne Besitzer (aus 1.x) übernehmen"""
    store = db.scalar(select(Store).where(Store.owner_id.is_(None)))
    if store is not None:
        # vor dem Zuordnen prüfen, sonst findet die Abfrage dieses Lager selbst
        main = _main(db, user.id) is None
        store.owner_id, store.name, store.main = user.id, _store_name(user), main
    # Betrieb und Adresse gehören jetzt zu ihm, nicht zu allen
    for key in PERSONAL:
        row = db.get(Setting, key)
        if row is not None and db.get(UserSetting, (user.id, key)) is None:
            db.add(UserSetting(user_id=user.id, key=key, value=row.value))
    for column in (Animal.created_by, Batch.created_by, StockItem.created_by, PrintJob.user_id):
        db.execute(update(column.class_).where(column.is_(None)).values({column.key: user.id}))
    db.flush()


_creating = threading.Lock()


def _store_name(user: User) -> str:
    return f"Lager {user.display_name}"[:100]


def _main(db: Session, user_id: str) -> Store | None:
    return db.scalar(select(Store).where(Store.owner_id == user_id, Store.main.is_(True)))


def main_store(db: Session, user: User) -> Store:
    """Hauptlager; wird beim ersten Mal angelegt. Der erste Administrator bekommt dabei, was es vor den Benutzern gab."""
    store = _main(db, user.id)
    if store is not None:
        return store
    # eine Seite fragt mehreres gleichzeitig ab: nur die erste Anfrage legt an
    with _creating:
        return _main(db, user.id) or _create_main(db, user)


def _create_main(db: Session, user: User) -> Store:
    store = None
    # „erster“ = noch kein Administrator hat ein Lager; andere Benutzer können schon vorher da gewesen sein
    others = select(Store.id).join(User, User.id == Store.owner_id).where(User.role == "admin").limit(1)
    if user.role == "admin" and db.scalar(others) is None:
        claim(db, user)
        store = _main(db, user.id)
    if store is None:
        from .seed import LOCATIONS

        store = Store(name=_store_name(user), owner_id=user.id, main=True)
        db.add(store)
        db.flush()
        for i, (name, days) in enumerate(LOCATIONS):
            db.add(Location(store_id=store.id, name=name, external=False, max_age_days=days, sort=i * 10, active=True))
    db.commit()
    return store


@dataclass(frozen=True)
class Spot:
    store: Store
    location: Location | None

    @property
    def location_id(self) -> int | None:
        return self.location.id if self.location else None

    @property
    def external(self) -> bool:
        return self.location is not None and self.location.external


class Access:
    """Rechte der aktuellen Anfrage"""

    def __init__(self, db: Session, login: Login) -> None:
        self.db = db
        self.login = login
        self.user = db.get(User, login.user_id)
        assert self.user is not None
        self.main_id = main_store(db, self.user).id
        self.stores = {s.id: s for s in db.scalars(select(Store).order_by(Store.id))}
        self.owners = {u.id: u for u in db.scalars(select(User))}
        self.levels = {i: level for i, s in self.stores.items() if (level := self._level(s))}
        self.readable = {i for i, level in self.levels.items() if level in READ}

    def _level(self, store: Store) -> str | None:
        if store.owner_id == self.login.user_id:
            return "own"
        own = next((s.level for s in store.shares if s.user_id == self.login.user_id), None)
        if "take" in (own, store.share_all):
            return "take"
        if own or store.share_all:
            return "view"
        owner = self.owners.get(store.owner_id or "")
        # Hauptlager entstehen mit der ersten Anmeldung: nur Eingeladene kommen hier nicht vor
        return "give" if store.main and owner is not None and owner.active else None

    def can_write(self, store_id: int | None) -> bool:
        return self.levels.get(store_id or 0) in WRITE

    def spot_id(self, store_id: int, location_id: int | None) -> int | None:
        if location_id is not None:
            return location_id
        return None if store_id == self.main_id else -store_id

    def find(self, spot: int | None) -> Spot | None:
        """Platz zur Nummer, None wenn es ihn nicht gibt oder er diesem Benutzer nichts angeht"""
        if spot is None or spot < 0:
            store = self.stores.get(self.main_id if spot is None else -spot)
            return Spot(store, None) if store is not None and store.id in self.levels else None
        loc = self.db.get(Location, spot)
        if loc is None or loc.store_id not in self.readable:
            return None
        return Spot(self.stores[loc.store_id], loc)

    def may_edit(self, created_by: str | None) -> bool:
        return self.login.is_admin or created_by == self.login.user_id


def user_data(db: Session, user_id: str) -> int:
    """Einträge, die beim Löschen des Benutzers verloren gingen"""
    own = select(Store.id).where(Store.owner_id == user_id)
    return sum(
        db.scalar(select(func.count()).select_from(model).where(cond)) or 0
        for model, cond in (
            (StockPlacement, StockPlacement.store_id.in_(own)), (Animal, Animal.created_by == user_id),
        )
    )
