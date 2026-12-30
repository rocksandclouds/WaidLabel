import base64
import io
import sqlite3
import zipfile

JPG = b"\xff\xd8\xff\xe0bild"
OCTET = {"Content-Type": "application/octet-stream"}


def _fill(client):
    url = "data:image/jpeg;base64," + base64.b64encode(JPG).decode()
    animal = client.post("/api/animals", json={"species": "Reh", "harvested_on": "2026-12-29", "lat": 48.5, "lon": 11.5}).json()["id"]
    photo = client.post(f"/api/animals/{animal}/photos", json={"image": url, "thumb": url}).json()["name"]
    batch = client.post("/api/batches", json={"number": 7, "produced_on": "2026-12-30"}).json()["id"]
    loc = client.get("/api/locations").json()[0]["id"]
    place = [{"location_id": loc, "quantity": 1}]
    items = [
        {"code": "AAAAAA", "kind": "meat", "title": "Reh", "data": {"species": "Reh", "cut": "Keule", "weight_g": 900},
         "produced_on": "2026-12-30", "animal_id": animal, "placements": place},
        {"code": "BBBBBB", "kind": "sausage", "title": "Wurst", "produced_on": "2026-12-30", "batch_id": batch, "placements": place,
         "data": {"sausage_type": "Reh", "sausage_style": "Käse", "title": "Wurst", "ingredients": "", "weight": "4 Stück"}},
    ]
    job = {"kind": "meat", "title": "Reh", "label_count": 1, "production_date": "2026-12-30",
           "data": {"species": "Reh", "items": [{"cut": "Keule", "weight_g": 900, "quantity": 1}]}}
    r = client.post("/api/stock/book", json={"items": items, "job": job})
    assert r.status_code in (200, 201), r.text
    return photo


def _counts(client):
    c = client.get("/api/backup/movements").json()
    return c["stock"], c["animals"], c["batches"], c["history"]


def _master(client):
    s = client.get("/api/settings").json()
    return (
        [client.get(f"/api/master/{k}").json() for k in ("species", "cut", "sausage_type", "sausage_style", "household_item", "animal_type")],
        client.get("/api/templates").json(), client.get("/api/locations").json(), s, client.get("/api/assets/pictograms").json(),
    )


def test_clear_keeps_master_data_and_can_be_undone(client):
    photo = _fill(client)
    client.put("/api/settings", json={"batch_start": 5})
    client.post("/api/locations", json={"name": "Freund", "external": True})
    before = _master(client)
    assert _counts(client) == (2, 1, 1, 1)
    for areas, status in ((["animals"], 409), (["batches", "history"], 409), ([], 422), (["templates"], 422)):
        assert client.post("/api/backup/movements/clear", json={"areas": areas}).status_code == status
    assert client.post("/api/backup/movements/clear", json={"areas": ["history"]}).status_code == 200
    assert _counts(client) == (2, 1, 1, 0)
    r = client.post("/api/backup/movements/clear", json={"areas": ["stock", "animals", "batches", "history"]})
    assert _counts(client) == (0, 0, 0, 0) and client.get("/api/stock?include_empty=true").json() == []
    assert _master(client) == before
    assert client.get("/api/batches/next-number").json() == {"number": 5}
    # die Sicherung von eben holt alles samt Foto zurück
    name = r.json()["previous"]
    assert "vor-loeschen" in name and name in [b["name"] for b in client.get("/api/backup").json()]
    assert client.post("/api/backup/restore", json={"name": name}).status_code == 200
    assert _counts(client) == (2, 1, 1, 0) and _master(client) == before
    assert client.get(f"/api/photos/{photo}.jpg").content == JPG


def test_download_and_upload(client, tmp_path):
    photo = _fill(client)
    r = client.get("/api/backup/download")
    assert r.status_code == 200 and "WaidLabel-Sicherung_" in r.headers["content-disposition"]
    data = r.content
    assert set(zipfile.ZipFile(io.BytesIO(data)).namelist()) == {"waidlabel.db", f"photos/{photo}.jpg", f"photos/{photo}-t.jpg"}
    # wie auf einem neuen Server: Daten und Fotos weg
    client.post("/api/backup/movements/clear", json={"areas": ["stock", "animals", "batches", "history"]})
    for f in (tmp_path / "photos").iterdir():
        f.unlink()
    r = client.post("/api/backup/upload", content=data, headers=OCTET)
    assert r.status_code == 200 and "vor-wiederherstellung" in r.json()["previous"]
    assert _counts(client) == (2, 1, 1, 1)
    assert client.get(f"/api/photos/{photo}.jpg").content == JPG
    # danach normal weiterarbeiten, keine Reste
    assert client.post("/api/stock/AAAAAA/take", json={"location_id": 1, "quantity": 1}).status_code == 200
    assert not list(tmp_path.glob("tmp-*"))


def test_restore_rejects_foreign_files(client, tmp_path):
    _fill(client)

    def zipped(**files):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for name, content in files.items():
                z.writestr(name.replace("__", "."), content)
        return buf.getvalue()

    foreign = tmp_path / "x.db"
    con = sqlite3.connect(foreign)
    con.execute("CREATE TABLE alembic_version (version_num TEXT)")
    con.execute("INSERT INTO alembic_version VALUES ('0001')")
    con.commit()
    con.close()
    good = zipfile.ZipFile(io.BytesIO(client.get("/api/backup/download").content)).read("waidlabel.db")
    newer = tmp_path / "newer.db"
    newer.write_bytes(good)
    con = sqlite3.connect(newer)
    con.execute("UPDATE alembic_version SET version_num = '9999'")
    con.commit()
    con.close()
    for bad in (b"", b"kein bild", foreign.read_bytes(), zipped(a="b"), zipped(waidlabel__db="x"), good[: len(good) // 2], newer.read_bytes()):
        r = client.post("/api/backup/upload", content=bad, headers=OCTET)
        assert r.status_code == 422, r.text
    assert "neueren" in r.json()["detail"]
    # Pfade außerhalb von photos/ werden nicht entpackt
    evil = zipped(**{"waidlabel__db": good, "../evil__jpg": JPG, "photos/../../evil__jpg": JPG})
    assert client.post("/api/backup/upload", content=evil, headers=OCTET).status_code == 200
    assert not list(tmp_path.rglob("evil*"))
    assert client.post("/api/backup/upload", content=good, headers={"Content-Type": "text/plain"}).status_code == 415
    for name in ("../waidlabel.db", "waidlabel-20260101-000000.db", "x"):
        assert client.post("/api/backup/restore", json={"name": name}).status_code == 404
    assert _counts(client) == (2, 1, 1, 1) and not list(tmp_path.glob("tmp-*"))


def test_restore_older_version(client, tmp_path):
    """Sicherung von v1.2.2 (Schema 0004) wird beim Einspielen angehoben"""
    from waidlabel.cli import upgrade

    old = tmp_path / "old.db"
    from alembic import command
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", "waidlabel/migrations")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{old}")
    command.upgrade(cfg, "0004")
    con = sqlite3.connect(old)
    con.execute(
        "INSERT INTO print_jobs (kind, title, template_name, data, label_count, created_at) "
        "VALUES ('meat', 'Alt', '', '{\"species\": \"Reh\", \"items\": []}', 3, '2026-12-01 10:00:00')"
    )
    con.commit()
    con.close()
    _fill(client)
    assert client.post("/api/backup/upload", content=old.read_bytes(), headers=OCTET).status_code == 200
    assert _counts(client) == (0, 0, 0, 1)
    assert client.get("/api/history").json()["items"][0]["title"] == "Alt"
    assert client.get("/api/animals").json() == [] and client.get("/api/locations").json()
    upgrade()  # schon aktuell
