"""Mehrere Benutzer: eigene Lager, Freigaben, Privates in der Strecke"""
import base64
import sqlite3
import threading

import pytest
from conftest import ORIGIN, add_login
from fastapi.testclient import TestClient
from test_stock import _meat, _qty, _sausage

ANIMAL = {"species": "Reh", "harvested_on": "2026-12-01", "place": "Kanzel 3", "lat": 48.5, "lon": 11.5}
JPG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0bild").decode()


@pytest.fixture
def anna(app):
    with TestClient(app, base_url=ORIGIN) as c:
        add_login(c, "anna")
        c.get("/api/stores")  # erste Anmeldung: Hauptlager entsteht
        yield c


def _store(c):
    return next(s for s in c.get("/api/stores").json() if s["level"] == "own" and s["main"])


def _places(c):
    return {x["name"]: x["id"] for x in c.get("/api/locations").json() if x["level"] == "own"}


def _id(c):
    return c.get("/api/auth/state").json()["user"]["id"]


def _share(c, share_all=None, shares=()):
    s = _store(c)
    r = c.put(f"/api/stores/{s['id']}", json={"name": s["name"], "share_all": share_all, "shares": list(shares)})
    assert r.status_code == 200, r.text
    return s["id"]


def _book(c, *items):
    r = c.post("/api/stock/book", json={"items": list(items)})
    assert r.status_code == 201, r.text
    return r.json()["items"]


def _codes(c, **params):
    return {i["code"] for i in c.get("/api/stock", params=params).json()}


def test_private_by_default(member, anna):
    truhe = _places(member)["Gefriertruhe"]
    _book(member, _meat("AAAAAA", None, truhe))
    assert _store(member)["name"] == "Lager Max"
    # Anna hat eigene Orte mit eigenen Nummern und sieht von Max nur, dass es ihn gibt
    assert _places(anna).keys() == {"Kühlschrank", "Gefriertruhe"} and truhe not in _places(anna).values()
    assert [(s["owner"], s["level"]) for s in anna.get("/api/stores").json()] == [("Anna", "own"), ("Max", "give")]
    assert _codes(anna) == _codes(anna, include_empty=True) == set()
    assert anna.get("/api/stock/AAAAAA").status_code == 403
    for path, body in (
        ("stock/AAAAAA/take", {"location_id": truhe, "quantity": 1}),
        ("stock/AAAAAA/move", {"from_id": truhe, "to_id": None, "quantity": 1}),
    ):
        assert anna.post(f"/api/{path}", json=body).status_code == 403
    assert anna.delete("/api/stock/AAAAAA").status_code == 403
    assert anna.put(f"/api/locations/{truhe}", json={"name": "x"}).status_code == 404
    assert anna.delete(f"/api/locations/{truhe}").status_code == 404
    assert anna.post("/api/locations/reorder", json={"ids": [truhe]}).status_code == 404
    assert anna.post("/api/stock/inventory", json={"location_id": truhe, "counts": {}}).status_code == 422
    # in fremde Orte einbuchen geht nicht
    assert anna.post("/api/stock/book", json={"items": [_meat("BBBBBB", None, truhe)]}).status_code == 422
    sid = _store(member)["id"]
    assert anna.put(f"/api/stores/{sid}", json={"name": "x", "share_all": "take"}).status_code == 404
    assert anna.post("/api/locations", json={"name": "x", "store_id": sid}).status_code == 404


@pytest.mark.parametrize("everyone", [True, False])
def test_share_view_and_take(member, anna, everyone):
    truhe, kuehl = _places(member)["Gefriertruhe"], _places(member)["Kühlschrank"]
    _book(member, _meat("AAAAAA", None, truhe))

    def share(level):
        _share(member, *((level,) if everyone else (None, [{"user_id": _id(anna), "level": level}])))

    share("view")
    assert _codes(anna) == {"AAAAAA"} and _qty(anna.get("/api/stock/AAAAAA").json()) == {truhe: 1}
    assert anna.post("/api/stock/AAAAAA/take", json={"location_id": truhe, "quantity": 1}).status_code == 403
    assert anna.post("/api/stock/inventory", json={"location_id": truhe, "counts": {}}).status_code == 403
    assert anna.post("/api/stock/book", json={"items": [_meat("BBBBBB", None, truhe)]}).status_code == 403
    # wer sonst noch freigegeben ist, sieht nur der Besitzer
    seen = next(s for s in anna.get("/api/stores").json() if s["owner"] == "Max")
    assert (seen["level"], seen["share_all"], seen["shares"]) == ("view", None, [])

    share("take")
    item = anna.post("/api/stock/AAAAAA/move", json={"from_id": truhe, "to_id": kuehl, "quantity": 1}).json()
    assert item["moves"][0]["by_name"] == "Anna" and item["moves"][0]["to_name"] == "Lager Max: Kühlschrank"
    assert anna.post("/api/stock/AAAAAA/take", json={"location_id": kuehl, "quantity": 1}).status_code == 200
    move = member.get("/api/stock/AAAAAA").json()["moves"][0]
    assert (move["by_name"], move["from_name"], move["can_undo"]) == ("Anna", "Kühlschrank", True)
    assert anna.delete("/api/stock/AAAAAA").status_code == 403
    # Orte und Freigaben verwaltet nur der Besitzer
    assert anna.put(f"/api/locations/{truhe}", json={"name": "x"}).status_code == 404

    _share(member)
    assert anna.get("/api/stock/AAAAAA").status_code == 403


def test_give_to_member(member, anna):
    truhe, sid = _places(member)["Gefriertruhe"], _store(anna)["id"]
    _book(member, _meat("AAAAAA", None, truhe), _meat("BBBBBB", None, -sid))
    item = member.post("/api/stock/AAAAAA/move", json={"from_id": truhe, "to_id": -sid, "quantity": 1}).json()
    # Max sieht, wohin es ging, aber nicht mehr, wo es liegt
    assert item["placements"] == [] and item["elsewhere"] == 1 and item["moves"][0]["to_name"] == "Anna"
    assert _codes(member) == set() and _codes(member, include_empty=True) == {"AAAAAA", "BBBBBB"}
    got = anna.get("/api/stock/AAAAAA").json()
    assert _qty(got) == {None: 1} and got["moves"][0]["from_name"] == "Max" and len(got["moves"]) == 1
    # Hinweis nur beim Empfänger und nur, bis es eingelagert ist
    assert got["placements"][0]["given_by"] == "Max"
    assert anna.get("/api/stock/BBBBBB").json()["placements"][0]["given_by"] == "Max"
    anna.post("/api/stock/BBBBBB/move", json={"from_id": None, "to_id": _places(anna)["Gefriertruhe"], "quantity": 1})
    assert anna.get("/api/stock/BBBBBB").json()["placements"][0]["given_by"] == ""
    # zurückgeben geht genauso
    back = -_store(member)["id"]
    anna.post("/api/stock/BBBBBB/move", json={"from_id": _places(anna)["Gefriertruhe"], "to_id": back, "quantity": 1})
    assert member.get("/api/stock/BBBBBB").json()["placements"][0]["given_by"] == "Anna"
    assert member.post("/api/stock/AAAAAA/take", json={"location_id": -sid, "quantity": 1}).status_code == 403
    assert member.delete("/api/stock/AAAAAA").status_code == 403
    # Versehen: Max holt es zurück
    item = member.post(f"/api/stock/moves/{item['moves'][0]['id']}/undo").json()
    assert _qty(item) == {truhe: 1}
    assert anna.get("/api/stock/AAAAAA").status_code == 403
    # eingelagert ist es nicht mehr dort, wo Max es hingelegt hat
    item = member.post("/api/stock/AAAAAA/move", json={"from_id": truhe, "to_id": -sid, "quantity": 1}).json()
    anna.post("/api/stock/AAAAAA/move", json={"from_id": None, "to_id": _places(anna)["Gefriertruhe"], "quantity": 1})
    assert member.post(f"/api/stock/moves/{item['moves'][0]['id']}/undo").status_code == 409
    moves = member.get("/api/stock/AAAAAA").json()["moves"]
    assert len(moves) == 2  # was Anna danach damit macht, bleibt bei ihr


def test_sausage_shared_batch(member, anna):
    batch = member.post("/api/batches", json={"produced_on": "2026-12-29"}).json()
    sid, truhe = _store(anna)["id"], _places(member)["Gefriertruhe"]
    item = _book(member, _sausage("DDDDDD", batch["id"], (truhe, 6), (-sid, 4)))[0]
    assert _qty(item) == {truhe: 6} and item["elsewhere"] == 4
    assert _qty(anna.get("/api/stock").json()[0]) == {None: 4}
    # Inventur bei Anna nimmt Max nichts weg
    mine = _places(anna)["Kühlschrank"]
    anna.post("/api/stock/inventory", json={"location_id": mine, "counts": {"DDDDDD": 6}})
    assert _qty(member.get("/api/stock/DDDDDD").json()) == {truhe: 6}
    # Nummern laufen gemeinsam weiter, bearbeiten darf der Erfasser
    assert anna.post("/api/batches", json={"produced_on": "2026-12-30"}).json()["number"] == batch["number"] + 1
    assert anna.put(f"/api/batches/{batch['id']}", json={"produced_on": "2026-12-01"}).status_code == 403
    assert anna.delete(f"/api/batches/{batch['id']}").status_code == 403


def test_inventory_finds_foreign_pack(member, anna):
    _book(member, _meat("AAAAAA", None, _places(member)["Gefriertruhe"]))
    body = {"location_id": _places(anna)["Gefriertruhe"], "counts": {"AAAAAA": 1}}
    assert anna.post("/api/stock/inventory", json=body).status_code == 403
    _share(member, "view")
    assert anna.post("/api/stock/inventory", json=body).status_code == 409
    _share(member, "take")
    assert anna.post("/api/stock/inventory", json=body).json() == {"missing": 0, "moved": 1, "added": 0}


def test_common_store(member, anna):
    r = member.post("/api/stores", json={"name": "Wildkammer", "share_all": "take"})
    sid = r.json()["id"]
    assert r.status_code == 201 and r.json()["main"] is False
    haken = member.post("/api/locations", json={"name": "Haken", "store_id": sid}).json()["id"]
    _book(anna, _meat("AAAAAA", None, haken))
    assert _codes(member) == {"AAAAAA"}
    assert member.delete(f"/api/stores/{sid}").status_code == 409
    anna.post("/api/stock/AAAAAA/take", json={"location_id": haken, "quantity": 1})
    assert member.delete(f"/api/stores/{_store(member)['id']}").status_code == 409
    assert anna.delete(f"/api/stores/{sid}").status_code == 404
    assert member.delete(f"/api/stores/{sid}").status_code == 204
    # nicht freigegebenes Zusatzlager ist für andere unsichtbar
    member.post("/api/stores", json={"name": "Geheim"})
    assert "Geheim" not in [s["name"] for s in anna.get("/api/stores").json()]


def test_animal_privacy(client, member, anna):
    a = member.post("/api/animals", json=ANIMAL).json()
    pic = member.post(f"/api/animals/{a['id']}/photos", json={"image": JPG, "thumb": JPG}).json()
    url, img = f"/api/animals/{a['id']}", f"/api/photos/{pic['name']}.jpg"
    seen = anna.get("/api/animals").json()[0]
    assert seen["creator"] == "Max" and not seen["can_edit"] and seen["lat"] == 48.5 and anna.get(img).status_code == 200
    assert anna.put(url, json=ANIMAL).status_code == 403 and anna.delete(url).status_code == 403
    assert anna.post(f"{url}/photos", json={"image": JPG, "thumb": JPG}).status_code == 403
    assert anna.delete(f"/api/photos/{pic['id']}").status_code == 403

    # Foto privat: auch nicht über die direkte Adresse
    assert client.patch(f"/api/photos/{pic['id']}", json={"private": True}).status_code == 403
    assert member.patch(f"/api/photos/{pic['id']}", json={"private": True}).json()["private"] is True
    for other in (anna, client):
        assert other.get("/api/animals").json()[0]["photos"] == [] and other.get(img).status_code == 404
    assert member.get(img).status_code == 200

    # Ort privat: der Administrator sieht ihn nicht und überschreibt ihn beim Bearbeiten nicht
    member.put(url, json={**ANIMAL, "place_private": True})
    got = client.get("/api/animals").json()[0]
    assert (got["place"], got["lat"], got["lon"], got["can_edit"], got["mine"]) == ("", None, None, True, False)
    client.put(url, json={**ANIMAL, "hunter": "Max", "place": "", "lat": None, "lon": None, "place_private": False})
    got = member.get("/api/animals").json()[0]
    assert (got["hunter"], got["place"], got["lat"], got["place_private"]) == ("Max", "Kanzel 3", 48.5, True)
    _book(member, _meat("AAAAAA", a["id"], -_store(anna)["id"]))
    assert anna.get("/api/stock/AAAAAA").json()["animal"]["place"] == ""

    # ganzes Stück privat
    member.put(url, json={**ANIMAL, "private": True})
    for other in (anna, client):
        assert other.get("/api/animals").json() == []
        assert other.put(url, json=ANIMAL).status_code == 404 and other.get(img).status_code == 404
        assert other.post("/api/stock/book", json={"items": [_meat("BBBBBB", a["id"])]}).status_code == 404
    assert anna.get("/api/stock/AAAAAA").json()["animal"] is None


def test_history_and_fields_are_personal(client, member, anna):
    job = member.post("/api/history", json={"kind": "meat", "title": "Reh", "data": {}, "label_count": 1}).json()["id"]
    assert member.get("/api/history").json()["total"] == 1
    for other in (anna, client):
        assert other.get("/api/history").json()["total"] == 0
        assert other.get(f"/api/history/{job}").status_code == 404 and other.delete(f"/api/history/{job}").status_code == 404
    fields = [{"key": "betrieb", "label": "Betrieb", "value": "Max"}]
    assert member.put("/api/settings", json={"business_fields": fields}).json()["business_fields"] == fields
    assert anna.get("/api/settings").json()["business_fields"][0]["value"] == ""
    for bad in ({"public_url": ORIGIN}, {"business_fields": fields, "batch_start": 3}):
        assert member.put("/api/settings", json=bad).status_code == 403


def test_delete_user_with_data(client, member, anna):
    _book(member, _meat("AAAAAA", None, _places(member)["Gefriertruhe"]))
    _share(anna, None, [{"user_id": _id(member), "level": "view"}])
    assert client.delete(f"/api/users/{_id(member)}").status_code == 409
    assert client.delete(f"/api/users/{_id(anna)}").status_code == 204
    assert {s["owner"] for s in member.get("/api/stores").json()} == {"Max"}


def test_parallel_first_requests(app):
    with TestClient(app, base_url=ORIGIN) as c:
        add_login(c, "neu")
        threads = [threading.Thread(target=c.get, args=("/api/locations",)) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert len(c.get("/api/stores").json()) == 1 and len(c.get("/api/locations").json()) == 2


def test_parallel_take(member):
    """Zwei Entnahmen gleichzeitig: keine geht verloren"""
    from sqlalchemy.orm.exc import StaleDataError

    from waidlabel.db import session_scope
    from waidlabel.models import StockPlacement

    _book(member, _sausage("DDDDDD", member.post("/api/batches", json={"produced_on": "2026-12-29"}).json()["id"], (None, 5)))
    with session_scope() as one, session_scope() as two:
        a, b = one.query(StockPlacement).one(), two.query(StockPlacement).one()
        a.quantity -= 1
        one.commit()
        b.quantity -= 1
        with pytest.raises(StaleDataError):
            two.commit()


def test_migration_first_admin_gets_everything(tmp_path, monkeypatch):
    """1.3 → 2.0: Bestand, Strecke, Historie und Betriebsfelder gehören dem ersten Administrator"""
    from alembic import command
    from alembic.config import Config

    from waidlabel import config, db
    from waidlabel.cli import main

    path = tmp_path / "waidlabel.db"
    cfg = Config()
    cfg.set_main_option("script_location", "waidlabel/migrations")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    command.upgrade(cfg, "0008")
    con = sqlite3.connect(path)
    con.executescript("""
        INSERT INTO locations (id, name, external, max_age_days, sort, active) VALUES (4, 'Truhe', 0, 365, 0, 1), (7, 'Freund', 1, NULL, 10, 1);
        INSERT INTO animals (id, species, animal_type, harvested_on, hunter, place, created_at) VALUES (3, 'Reh', '', '2026-12-01', '', '', '2026-12-01');
        INSERT INTO stock_items (id, code, kind, title, data, produced_on, animal_id, created_at)
            VALUES (1, 'AAAAAA', 'meat', 'Reh', '{}', '2026-12-02', 3, '2026-12-02'), (2, 'BBBBBB', 'meat', 'Reh', '{}', '2026-12-02', 3, '2026-12-02');
        INSERT INTO stock_placements (item_id, location_id, quantity, since) VALUES (1, 4, 1, '2026-12-02'), (2, NULL, 1, '2026-12-02');
        INSERT INTO stock_moves (item_id, action, quantity, from_id, to_id, from_name, to_name, since, created_at)
            VALUES (1, 'move', 1, NULL, 4, '', 'Truhe', '2026-12-02', '2026-12-02');
        INSERT INTO print_jobs (kind, title, template_name, data, label_count, created_at) VALUES ('meat', 'Reh', '', '{}', 1, '2026-12-02');
        INSERT INTO settings (key, value) VALUES ('business_fields', '[{"key": "betrieb", "label": "B", "value": "Hof"}]');
    """)
    con.close()
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0008")
    command.upgrade(cfg, "head")

    monkeypatch.setenv("WAIDLABEL_DATA_DIR", str(tmp_path))
    config.get_settings.cache_clear()
    db.reset_engine()
    main(["init"])
    from waidlabel.web.app import create_app

    app = create_app()
    chef, max_ = TestClient(app, base_url=ORIGIN), TestClient(app, base_url=ORIGIN)
    add_login(max_, "max")
    add_login(chef, "chef", "admin")
    # auch wenn ein anderer zuerst da ist, bekommt der Administrator die Daten
    assert _codes(max_) == set() and max_.get("/api/settings").json()["business_fields"][0]["value"] == ""
    assert _codes(chef) == {"AAAAAA", "BBBBBB"}
    assert {x["name"] for x in chef.get("/api/locations").json() if x["level"] == "own"} == {"Truhe", "Freund"}
    assert chef.get("/api/animals").json()[0]["mine"] and chef.get("/api/history").json()["total"] == 1
    assert chef.get("/api/settings").json()["business_fields"][0]["value"] == "Hof"
    item = chef.get("/api/stock/AAAAAA").json()
    assert _qty(item) == {4: 1}
    assert _qty(chef.post(f"/api/stock/moves/{item['moves'][0]['id']}/undo").json()) == {None: 1}
    db.reset_engine()
    config.get_settings.cache_clear()
