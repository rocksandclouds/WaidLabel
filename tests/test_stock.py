import sqlite3

ANIMAL = {"species": "Reh", "sex": "w", "animal_type": "Schmalreh", "harvested_on": "2026-05-03",
          "hunter": "Max", "place": "Eichberg", "dressed_weight_g": 12500}


def test_animals(client):
    a = client.post("/api/animals", json=ANIMAL)
    assert a.status_code == 201
    aid = a.json()["id"]
    assert a.json() == {"id": aid, **ANIMAL}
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


def test_public_url(client):
    s = client.get("/api/settings").json()
    assert (s["public_url"], s["batch_start"]) == ("", 1)
    r = client.put("/api/settings", json={"public_url": " https://waidlabel.example.de/ "})
    assert r.json()["public_url"] == "https://waidlabel.example.de"
    assert r.json()["business_fields"] == s["business_fields"]
    for bad in ("waidlabel.example.de", "javascript:alert(1)", "https://x.de/#/a"):
        assert client.put("/api/settings", json={"public_url": bad}).status_code == 422, bad
    assert client.put("/api/settings", json={"public_url": ""}).json()["public_url"] == ""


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
    assert {"animals", "batches", "locations"} <= tables
    con.close()
    command.downgrade(cfg, "0004")
