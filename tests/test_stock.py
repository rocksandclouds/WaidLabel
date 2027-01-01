import sqlite3

ANIMAL = {"species": "Reh", "sex": "w", "animal_type": "Schmalreh", "harvested_on": "2026-05-03",
          "hunter": "Max", "place": "Eichberg", "dressed_weight_g": 12500}


def test_animals(client):
    a = client.post("/api/animals", json=ANIMAL)
    assert a.status_code == 201
    aid = a.json()["id"]
    assert a.json() == {"id": aid, **ANIMAL, "lat": None, "lon": None, "photos": [], "private": False, "place_private": False,
                        "creator": "Chef", "mine": True, "can_edit": True}
    newer = client.post("/api/animals", json={"species": " Wildschwein ", "harvested_on": "2026-11-20"}).json()
    assert newer["species"] == "Wildschwein" and newer["sex"] is None and newer["dressed_weight_g"] is None
    assert [x["id"] for x in client.get("/api/animals").json()] == [newer["id"], aid]
    r = client.put(f"/api/animals/{aid}", json={**ANIMAL, "place": "Tannengrund"})
    assert r.json()["place"] == "Tannengrund"
    assert client.delete(f"/api/animals/{aid}").status_code == 204
    assert client.delete(f"/api/animals/{aid}").status_code == 404


def test_animal_validation(client):
    for bad in ({"species": "  "}, {"sex": "x"}, {"harvested_on": "2026-02-31"}, {"dressed_weight_g": 0}):
        assert client.post("/api/animals", json={**ANIMAL, **bad}).status_code == 422, bad


def test_animal_types_seeded(client):
    types = client.get("/api/master/animal_type").json()
    assert [t["name"] for t in types if t["group"] == "Reh"] == ["Kitz", "Schmalreh", "Ricke", "Jährlingsbock", "Bock"]
    species = {s["name"] for s in client.get("/api/master/species").json()}
    assert {t["group"] for t in types} <= species


def test_batches(client):
    assert client.get("/api/batches/next-number").json() == {"number": 1}
    client.put("/api/settings", json={"batch_start": 5})
    first = client.post("/api/batches", json={"produced_on": "2026-12-29"}).json()
    assert first["number"] == 5
    second = client.post("/api/batches", json={"produced_on": "2026-12-30", "note": "mit Käse"}).json()
    assert second["number"] == 6
    assert client.post("/api/batches", json={"number": 5, "produced_on": "2026-12-30"}).status_code == 409
    r = client.put(f"/api/batches/{second['id']}", json={"number": 5, "produced_on": "2026-12-30"})
    assert r.status_code == 409 and "#5" in r.json()["detail"]
    # ohne Nummer bleibt sie beim Bearbeiten erhalten
    r = client.put(f"/api/batches/{second['id']}", json={"produced_on": "2026-12-31"})
    assert (r.json()["number"], r.json()["produced_on"]) == (6, "2026-12-31")
    assert [b["number"] for b in client.get("/api/batches").json()] == [6, 5]


def test_locations(client):
    seeded = client.get("/api/locations").json()
    assert [(x["name"], x["max_age_days"]) for x in seeded] == [("Kühlschrank", 5), ("Gefriertruhe", 365)]
    ext = client.post("/api/locations", json={"name": "Freund", "external": True, "max_age_days": 9}).json()
    assert ext["external"] and ext["max_age_days"] is None
    assert client.post("/api/locations", json={"name": "kühlschrank"}).status_code == 409
    keller = client.post("/api/locations", json={"name": "Kühlschrank Keller", "max_age_days": 7}).json()
    ids = [keller["id"], seeded[1]["id"], seeded[0]["id"]]
    assert client.post("/api/locations/reorder", json={"ids": ids}).status_code == 204
    # externe Empfänger stehen immer hinter den Lagerorten
    assert [x["id"] for x in client.get("/api/locations").json()] == [*ids, ext["id"]]
    body = {"name": "Kühlschrank Keller", "external": True}
    assert client.put(f"/api/locations/{keller['id']}", json=body).status_code == 422
    r = client.put(f"/api/locations/{keller['id']}", json={"name": "Kühlschrank Keller", "active": False})
    assert r.json()["active"] is False


def test_deleted_locations_stay_deleted(client):
    from waidlabel.db import session_scope
    from waidlabel.seed import seed

    for loc in client.get("/api/locations").json():
        client.delete(f"/api/locations/{loc['id']}")
    with session_scope() as db:
        assert "locations" not in seed(db)
    assert client.get("/api/locations").json() == []


def test_map_layers(client):
    assert client.get("/api/settings").json()["map_layers"] == ["osm", "topo", "bayern", "esri"]
    assert client.put("/api/settings", json={"map_layers": ["bayern", "osm"]}).json()["map_layers"] == ["bayern", "osm"]
    for bad in ([], ["google"], ["osm", "osm"]):
        assert client.put("/api/settings", json={"map_layers": bad}).status_code == 422
    # andere Einstellungen speichern lässt die Auswahl unverändert
    assert client.put("/api/settings", json={"batch_start": 5}).json()["map_layers"] == ["bayern", "osm"]


def test_public_url(client):
    s = client.get("/api/settings").json()
    assert (s["public_url"], s["batch_start"]) == ("", 1)
    r = client.put("/api/settings", json={"public_url": " https://waidlabel.example.de/ "})
    assert r.json()["public_url"] == "https://waidlabel.example.de"
    assert r.json()["business_fields"] == s["business_fields"]
    for bad in ("waidlabel.example.de", "javascript:alert(1)", "https://x.de/#/a"):
        assert client.put("/api/settings", json={"public_url": bad}).status_code == 422, bad
    assert client.put("/api/settings", json={"public_url": ""}).json()["public_url"] == ""


def _setup(client):
    loc = {x["name"]: x["id"] for x in client.get("/api/locations").json()}
    loc["Freund"] = client.post("/api/locations", json={"name": "Freund", "external": True}).json()["id"]
    animal = client.post("/api/animals", json=ANIMAL).json()["id"]
    batch = client.post("/api/batches", json={"number": 5, "produced_on": "2026-12-29"}).json()["id"]
    return loc, animal, batch


def _meat(code, animal=None, location=None):
    return {"code": code, "kind": "meat", "title": "Reh – Keule", "produced_on": "2026-12-01", "animal_id": animal,
            "data": {"species": "Reh", "cut": "Keule", "weight_g": 885},
            "placements": [{"location_id": location, "quantity": 1}]}


def _sausage(code, batch, *placements):
    return {"code": code, "kind": "sausage", "title": "Reh-Bratwurst – Käse", "produced_on": "2026-12-29",
            "batch_id": batch, "data": {"title": "Reh-Bratwurst"},
            "placements": [{"location_id": loc, "quantity": n} for loc, n in placements]}


def _qty(item):
    return {p["location_id"]: p["quantity"] for p in item["placements"]}


def test_codes(client):
    codes = client.post("/api/stock/codes", json={"count": 200}).json()["codes"]
    assert len(set(codes)) == 200
    assert all(len(c) == 6 and not set(c) & set("01OIL") for c in codes)
    assert client.post("/api/stock/codes", json={"count": 0}).status_code == 422


def test_book_meat_with_job(client):
    loc, animal, _ = _setup(client)
    job = {"kind": "meat", "title": "Reh", "data": {}, "label_count": 2}
    r = client.post("/api/stock/book", json={"job": job, "items": [_meat("AAAAAA", animal, loc["Gefriertruhe"]), _meat("BBBBBB")]})
    assert r.status_code == 201 and r.json()["job"]["title"] == "Reh"
    item = client.get("/api/stock/aaaaaa").json()
    assert item["animal"]["animal_type"] == "Schmalreh" and _qty(item) == {loc["Gefriertruhe"]: 1}
    assert item["moves"][0]["to_name"] == "Gefriertruhe"
    # doppelter Code: nichts wird gespeichert, auch kein Historien-Eintrag
    r = client.post("/api/stock/book", json={"job": job, "items": [_meat("CCCCCC"), _meat("AAAAAA")]})
    assert r.status_code == 409
    assert client.get("/api/stock/CCCCCC").status_code == 404
    assert client.get("/api/history").json()["total"] == 1
    # verwendete Stammdaten sind geschützt
    assert client.delete(f"/api/animals/{animal}").status_code == 409
    assert client.delete(f"/api/locations/{loc['Gefriertruhe']}").status_code == 409


def test_book_validation(client):
    loc, animal, batch = _setup(client)
    two = _meat("AAAAAA")
    two["placements"][0]["quantity"] = 2
    for bad, status in (
        (two, 422), (_meat("AAAAAO"), 422), (_meat("AAAAAA", 99), 404), (_meat("AAAAAA", None, 99), 422),
        ({**_sausage("AAAAAA", batch, (None, 1)), "animal_id": animal}, 422), (_sausage("AAAAAA", batch), 422),
    ):
        assert client.post("/api/stock/book", json={"items": [bad]}).status_code == status, bad
    assert client.get("/api/stock", params={"include_empty": True}).json() == []


def test_sausage_split_and_moves(client):
    loc, _, batch = _setup(client)
    truhe, kuehl, freund = loc["Gefriertruhe"], loc["Kühlschrank"], loc["Freund"]
    client.post("/api/stock/book", json={"items": [_sausage("DDDDDD", batch, (truhe, 9), (freund, 11))]})
    # Nachproduktion desselben Produkts der Charge: Menge kommt dazu
    r = client.post("/api/stock/book", json={"items": [_sausage("DDDDDD", batch, (truhe, 1))]})
    assert _qty(r.json()["items"][0]) == {truhe: 10, freund: 11}
    # gleicher Code in anderer Charge → abgelehnt
    assert client.post("/api/stock/book", json={"items": [_sausage("DDDDDD", None, (truhe, 1))]}).status_code == 409

    item = client.post("/api/stock/DDDDDD/take", json={"location_id": truhe, "quantity": 2}).json()
    assert _qty(item) == {truhe: 8, freund: 11} and item["moves"][0]["action"] == "take"
    assert client.post("/api/stock/DDDDDD/take", json={"location_id": truhe, "quantity": 9}).status_code == 409
    assert client.post("/api/stock/DDDDDD/take", json={"location_id": freund, "quantity": 1}).status_code == 422
    item = client.post(f"/api/stock/moves/{item['moves'][0]['id']}/undo").json()
    assert _qty(item) == {truhe: 10, freund: 11}

    item = client.post("/api/stock/DDDDDD/move", json={"from_id": truhe, "to_id": kuehl, "quantity": 10}).json()
    assert _qty(item) == {kuehl: 10, freund: 11}
    since = {p["location_id"]: p["since"] for p in item["placements"]}
    assert since[freund] == "2026-12-29" and since[kuehl] >= "2026-12-29"
    item = client.post(f"/api/stock/moves/{item['moves'][0]['id']}/undo").json()
    assert {p["location_id"]: p["since"] for p in item["placements"]} == {truhe: "2026-12-29", freund: "2026-12-29"}
    assert client.post(f"/api/stock/moves/{item['moves'][-1]['id']}/undo").status_code == 422

    # alles entnommen: nur noch extern → nicht mehr im Bestand, aber weiter abrufbar
    assert len(client.get("/api/stock").json()) == 1
    client.post("/api/stock/DDDDDD/take", json={"location_id": truhe, "quantity": 10})
    assert client.get("/api/stock").json() == []
    assert len(client.get("/api/stock", params={"batch_id": batch, "include_empty": True}).json()) == 1
    assert client.delete(f"/api/batches/{batch}").status_code == 409
    assert client.delete("/api/stock/DDDDDD").status_code == 204
    assert client.delete(f"/api/batches/{batch}").status_code == 204


def test_first_storage_keeps_production_date(client):
    loc, _, _ = _setup(client)
    client.post("/api/stock/book", json={"items": [_meat("EEEEEE")]})
    item = client.post("/api/stock/EEEEEE/move", json={"to_id": loc["Gefriertruhe"], "quantity": 1}).json()
    assert item["placements"] == [{"location_id": loc["Gefriertruhe"], "quantity": 1, "since": "2026-12-01", "given_by": ""}]


def test_inventory(client):
    loc, _, batch = _setup(client)
    truhe, kuehl, freund = loc["Gefriertruhe"], loc["Kühlschrank"], loc["Freund"]
    client.post("/api/stock/book", json={"items": [
        _meat("AAAAAA", None, truhe), _meat("BBBBBB", None, truhe), _meat("CCCCCC", None, kuehl),
        _meat("DDDDDD", None, freund), _meat("EEEEEE", None, truhe),
        _sausage("FFFFFF", batch, (truhe, 9), (freund, 11), (kuehl, 1)),
    ]})
    client.post("/api/stock/EEEEEE/take", json={"location_id": truhe, "quantity": 1})
    # A da, B fehlt, C lag falsch, D zurückbekommen, E war doch noch da, Wurst: 2 mehr als gebucht (1 aus dem Kühlschrank)
    counts = {"AAAAAA": 1, "cccccc": 1, "DDDDDD": 1, "EEEEEE": 1, "FFFFFF": 11}
    r = client.post("/api/stock/inventory", json={"location_id": truhe, "counts": counts})
    assert r.json() == {"missing": 1, "moved": 3, "added": 2}
    got = {i["code"]: _qty(i) for i in client.get("/api/stock", params={"include_empty": True}).json()}
    assert got == {"AAAAAA": {truhe: 1}, "BBBBBB": {}, "CCCCCC": {truhe: 1}, "DDDDDD": {truhe: 1},
                   "EEEEEE": {truhe: 1}, "FFFFFF": {truhe: 11, freund: 11}}
    move = client.get("/api/stock/BBBBBB").json()["moves"][0]
    assert (move["action"], move["to_name"]) == ("take", "Inventur")
    assert _qty(client.post(f"/api/stock/moves/{move['id']}/undo").json()) == {truhe: 1}

    # zweimal dieselbe Zählung ändert nichts mehr
    same = {**counts, "BBBBBB": 1}
    r = client.post("/api/stock/inventory", json={"location_id": truhe, "counts": same})
    assert r.json() == {"missing": 0, "moved": 0, "added": 0}
    for bad, status in (({"AAAAAA": 2}, 422), ({"ZZZZZZ": 1}, 404), ({"AAAAAA": -1}, 422)):
        assert client.post("/api/stock/inventory", json={"location_id": truhe, "counts": bad}).status_code == status
    assert client.post("/api/stock/inventory", json={"location_id": freund, "counts": {}}).status_code == 422
    assert len(client.get("/api/stock").json()) == 6  # abgelehnte Zählungen ändern nichts


def test_animal_photos(client, tmp_path):
    import base64
    import os

    from waidlabel import photos
    from waidlabel.db import session_scope

    jpg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0bild").decode()
    body = {"image": jpg, "thumb": jpg}
    aid = client.post("/api/animals", json=ANIMAL).json()["id"]
    url = f"/api/animals/{aid}/photos"
    one, two = (client.post(url, json=body).json() for _ in range(2))
    assert client.get("/api/animals").json()[0]["photos"] == [one, two]
    # Bearbeiten lässt die Fotos unverändert
    assert client.put(f"/api/animals/{aid}", json=ANIMAL).json()["photos"] == [one, two]
    for q in ("", "?thumb=true"):
        r = client.get(f"/api/photos/{one['name']}.jpg{q}")
        assert r.status_code == 200 and r.content == b"\xff\xd8\xff\xe0bild" and r.headers["content-type"] == "image/jpeg"
    png = "data:image/jpeg;base64," + base64.b64encode(b"\x89PNG").decode()
    for bad in ("data:image/png;base64,AAAA", "data:image/jpeg;base64,***", png, "x"):
        assert client.post(url, json={**body, "image": bad}).status_code == 422
    assert client.post("/api/animals/999/photos", json=body).status_code == 404
    assert client.get("/api/photos/..%2Fwaidlabel.jpg").status_code in (404, 422)

    # Löschen: Eintrag weg, Datei bleibt bis zum Ablauf der Frist (für zurückgespielte Sicherungen)
    old = 0
    files = tmp_path / "photos"
    for f in files.iterdir():
        os.utime(f, (old, old))
    assert client.delete(f"/api/photos/{one['id']}").status_code == 204
    with session_scope() as db:
        assert photos.prune(db) == []
        os.utime(files / f"{one['name']}.jpg", (old, old))
        assert [f.name for f in photos.prune(db)] == [f"{one['name']}.jpg"]
    assert client.delete(f"/api/animals/{aid}").status_code == 204
    assert (files / f"{two['name']}.jpg").is_file()
    assert client.get("/api/animals").json() == []


def test_animal_position(client):
    a = client.post("/api/animals", json={**ANIMAL, "lat": 48.123456, "lon": 9.5}).json()
    assert (a["lat"], a["lon"]) == (48.123456, 9.5)
    for bad in ({"lat": 48.1}, {"lon": 9.5}, {"lat": 91, "lon": 9}, {"lat": 48, "lon": 181}):
        assert client.post("/api/animals", json={**ANIMAL, **bad}).status_code == 422
    a = client.put(f"/api/animals/{a['id']}", json={**ANIMAL, "lat": None, "lon": None}).json()
    assert (a["lat"], a["lon"]) == (None, None)


def test_migration_animal_photos(tmp_path):
    """0006 → head: Fotos und Position, vorhandene Strecke bleibt."""
    from alembic import command
    from alembic.config import Config

    db = tmp_path / "m.db"
    cfg = Config()
    cfg.set_main_option("script_location", "waidlabel/migrations")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    command.upgrade(cfg, "0006")
    con = sqlite3.connect(db)
    con.execute(
        "INSERT INTO animals (species, animal_type, harvested_on, hunter, place, created_at) "
        "VALUES ('Reh', '', '2026-05-03', '', '', '2026-05-03 10:00:00')"
    )
    con.commit()
    con.close()
    command.upgrade(cfg, "head")
    con = sqlite3.connect(db)
    assert con.execute("SELECT species, lat, lon FROM animals").fetchall() == [("Reh", None, None)]
    assert con.execute("SELECT count(*) FROM animal_photos").fetchone() == (0,)
    con.close()
    command.downgrade(cfg, "0006")


def test_migration_stock_base(tmp_path):
    """0004 → 0005: neue Tabellen, vorhandene Daten bleiben unverändert."""
    from alembic import command
    from alembic.config import Config

    db = tmp_path / "m.db"
    cfg = Config()
    cfg.set_main_option("script_location", "waidlabel/migrations")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    command.upgrade(cfg, "0004")
    con = sqlite3.connect(db)
    con.execute(
        "INSERT INTO print_jobs (kind, title, template_name, data, label_count, created_at) "
        "VALUES ('meat', 'Reh', '', '{}', 3, '2026-12-01 10:00:00')"
    )
    con.commit()
    con.close()
    command.upgrade(cfg, "head")
    con = sqlite3.connect(db)
    assert con.execute("SELECT title, label_count FROM print_jobs").fetchall() == [("Reh", 3)]
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"animals", "batches", "locations", "stock_items", "stock_placements", "stock_moves"} <= tables
    con.close()
    command.downgrade(cfg, "0004")
