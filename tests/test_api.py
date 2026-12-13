import json

def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_seed_master_data(client):
    species = client.get("/api/master/species").json()
    assert "Reh" in [s["name"] for s in species]
    cuts = client.get("/api/master/cut").json()
    assert any(c["name"] == "Keule (mit Knochen)" and c["group"] == "Keule" for c in cuts)
    styles = client.get("/api/master/sausage_style").json()
    assert not any(s["name"].startswith("Nürnberger ") for s in styles)
    feuer = next(s for s in styles if s["name"] == "Feuerwurst")
    assert feuer["recipe"][0]["name"] == "{sorte}" and feuer["recipe"][0]["grams"] == 527
    fett = next(r for r in feuer["recipe"] if r["name"] == "Schweinerückenfett")
    assert fett["fat_percent"] == 100
    chili = next(r for r in feuer["recipe"] if r["name"] == "Chili")
    assert chili["label_group"] == "Gewürze" and chili["show_percent"] is False
    assert any(r["name"] == "Käse" for r in feuer["recipe"])


def test_master_crud(client):
    r = client.post("/api/master/species", json={"name": "  Elch "})
    assert r.status_code == 201
    item = r.json()
    assert item["name"] == "Elch"
    r = client.put(f"/api/master/species/{item['id']}", json={"name": "Elch", "active": False})
    assert r.json()["active"] is False
    assert "Elch" not in [s["name"] for s in client.get("/api/master/species").json()]
    all_items = client.get("/api/master/species", params={"include_inactive": True}).json()
    assert "Elch" in [s["name"] for s in all_items]
    assert client.delete(f"/api/master/species/{item['id']}").status_code == 204
    assert client.post("/api/master/species", json={"name": "  "}).status_code == 422
    assert client.get("/api/master/unknown").status_code == 422


def test_templates(client):
    tpls = client.get("/api/templates", params={"kind": "meat"}).json()
    assert tpls and all(t["kind"] in ("meat", "any") for t in tpls)
    full = client.get(f"/api/templates/{tpls[0]['id']}").json()
    assert full["label"]["canvas"]["objects"]

    label = {
        "canvas": {"version": "7.0.0", "objects": []},
        "label": {"printDirection": "top", "size": {"width": 400, "height": 240}},
        "thumbnailBase64": "data:image/jpeg;base64,AAA",
    }
    r = client.post("/api/templates", json={"name": "Test", "kind": "any", "label": label})
    assert r.status_code == 201
    t = r.json()
    assert t["width_mm"] == 50 and t["thumbnail"].startswith("data:")
    assert "thumbnailBase64" not in t["label"]

    bad = client.post("/api/templates", json={"name": "x", "label": {"canvas": {}}})
    assert bad.status_code == 422

    dup = client.post(f"/api/templates/{t['id']}/duplicate").json()
    assert dup["name"] == "Test (Kopie)"
    r = client.patch(f"/api/templates/{dup['id']}", json={"name": "Neu", "kind": "sausage"})
    assert r.json()["kind"] == "sausage"
    assert client.delete(f"/api/templates/{dup['id']}").status_code == 204


def test_history(client):
    tpl = client.get("/api/templates").json()[0]
    body = {
        "kind": "meat", "title": "Reh", "template_id": tpl["id"], "production_date": "2026-12-12",
        "data": {"species": "Reh", "items": [{"cut": "Keule", "weight_g": 1240, "quantity": 1}]},
        "label_count": 1,
    }
    r = client.post("/api/history", json=body)
    assert r.status_code == 201
    job = r.json()
    assert job["template_name"] == tpl["name"]
    # Zeitstempel mit Zeitzone, damit der Browser ihn richtig in Ortszeit umrechnet
    stored = client.get(f"/api/history/{job['id']}").json()
    assert stored["created_at"].endswith(("Z", "+00:00"))
    page = client.get("/api/history", params={"kind": "meat"}).json()
    assert page["total"] == 1
    assert client.get("/api/history", params={"q": "nix"}).json()["total"] == 0
    # Template löschen → Historie bleibt
    client.delete(f"/api/templates/{tpl['id']}")
    assert client.get(f"/api/history/{job['id']}").json()["template_id"] is None
    bad = dict(body, production_date="12.12.2026")
    assert client.post("/api/history", json=bad).status_code == 422


def test_settings(client):
    s = client.get("/api/settings").json()
    assert any(f["key"] == "betrieb" for f in s["business_fields"])
    fields = [{"key": "betrieb", "label": "Betrieb", "value": "Jagd Müller"}]
    r = client.put("/api/settings", json={"business_fields": fields})
    assert r.json()["business_fields"][0]["value"] == "Jagd Müller"
    assert client.put("/api/settings", json={"business_fields": [{"key": "tier"}]}).status_code == 422
    assert client.put("/api/settings", json={"business_fields": [{"key": "Bad Key"}]}).status_code == 422


def test_spa_fallback(client):
    assert client.get("/").status_code == 503
    assert client.get("/api/nope").status_code == 404


def test_assets(client):
    assert client.get("/api/assets/fonts").json() == []  # Schriften: keine Startdaten
    font = {"family": "Hausschrift", "mimeType": "font/ttf", "gzippedDataB64": "H4sI"}
    assert client.put("/api/assets/fonts", json=[font]).status_code == 200
    assert client.get("/api/assets/fonts").json() == [font]
    assert client.put("/api/assets/icons", json=[{"name": "logo"}]).status_code == 422
    assert client.get("/api/assets/other").status_code == 422


def test_pictograms_seeded(client):
    pics = client.get("/api/assets/pictograms").json()
    by_name = {p["name"]: p for p in pics}
    assert "Hausschwein" in by_name and "Speck" in by_name["Hausschwein"]["keywords"]
    assert by_name["Reh"]["data"].startswith("data:image/svg+xml;base64,")
    meat = client.get("/api/templates", params={"kind": "meat"}).json()[0]
    label = client.get(f"/api/templates/{meat['id']}").json()["label"]
    assert any(o.get("text", "").startswith("{piktogramme|") for o in label["canvas"]["objects"])


def test_logos_seeded(client):
    icons = client.get("/api/assets/icons").json()
    assert {"WAIDFLEISCH", "WAIDWURSCHT"} <= {i["name"] for i in icons}
    assert all(i["data"].startswith("<svg") for i in icons)
    tpl = client.get("/api/templates", params={"kind": "sausage"}).json()[0]
    objects = client.get(f"/api/templates/{tpl['id']}").json()["label"]["canvas"]["objects"]
    logo = next(o for o in objects if o["type"] == "Image")
    assert logo["src"].startswith("data:image/svg+xml;base64,")
    assert all(o["fontFamily"] == "Josefin Sans Variable" for o in objects if o["type"] == "Textbox")


def test_default_templates_refreshed(client):
    from waidlabel.db import session_scope
    from waidlabel.models import Template
    from waidlabel.seed import seed

    tpls = client.get("/api/templates").json()
    untouched, edited = tpls[0], tpls[1]
    old = {"canvas": {"version": "7.0.0", "objects": []}, "label": {"printDirection": "top", "size": {"width": 1, "height": 1}}}
    with session_scope() as db:
        for t in db.query(Template).filter(Template.id.in_([untouched["id"], edited["id"]])):
            t.label = old
        db.commit()
    # vom Nutzer bearbeitet → kein Standard mehr
    client.patch(f"/api/templates/{edited['id']}", json={"name": edited["name"]})
    with session_scope() as db:
        assert seed(db).get("templates_updated") == 1
    assert client.get(f"/api/templates/{untouched['id']}").json()["label"]["canvas"]["objects"]
    assert client.get(f"/api/templates/{edited['id']}").json()["label"]["canvas"]["objects"] == []


def test_template_dpi(client):
    label = {
        "canvas": {"version": "7.0.0", "objects": []},
        "label": {"printDirection": "top", "size": {"width": 560, "height": 354}, "dpmm": 11.81},
    }
    t = client.post("/api/templates", json={"name": "300", "kind": "any", "label": label}).json()
    assert t["dpi"] == 300 and t["width_mm"] == 47.4 and t["height_mm"] == 30.0
    seeded = client.get("/api/templates").json()
    assert all(s["dpi"] in (203, 300) for s in seeded)


def test_restore_default_templates(client):
    tpls = client.get("/api/templates").json()
    t = tpls[0]
    broken = {"canvas": {"version": "7.0.0", "objects": []}, "label": {"printDirection": "top", "size": {"width": 472, "height": 354}}}
    client.patch(f"/api/templates/{t['id']}", json={"label": broken})
    client.delete(f"/api/templates/{tpls[1]['id']}")
    assert client.post("/api/templates/restore-defaults").json()["restored"] == 6
    after = client.get("/api/templates").json()
    assert len(after) == 6 and all(x["is_default"] and x["dpi"] == 203 for x in after)
    assert {x["name"] for x in after} >= {"Wildfleisch 50×70 quer", "Bratwurst 50×70 quer"}
    assert client.get(f"/api/templates/{t['id']}").json()["label"]["canvas"]["objects"]


def test_household_seeded(client):
    items = client.get("/api/master/household_item").json()
    mehl = next(i for i in items if i["name"] == "Mehl")
    assert mehl["group"] == "Backen" and any(i["group"] == "Gewürze & Kräuter" for i in items)
    tpls = client.get("/api/templates", params={"kind": "household"}).json()
    assert {t["name"] for t in tpls} == {"Haushalt 50×30", "Haushalt 50×30 mit Piktogramm"}
    assert all(t["width_mm"] == 50 and t["height_mm"] == 30 for t in tpls)
    assert not any(t["kind"] == "household" for t in client.get("/api/templates", params={"kind": "meat"}).json())
    pics = client.get("/api/assets/pictograms").json()
    salz = next(p for p in pics if p["name"] == "Salz")
    assert salz["kinds"] == ["household"]
    assert "kinds" not in next(p for p in pics if p["name"] == "Reh")
    job = {"kind": "household", "title": "Mehl", "data": {"items": [{"name": "Mehl", "extra": "", "quantity": 2}]}, "label_count": 2}
    assert client.post("/api/history", json=job).status_code == 201
    assert client.get("/api/history", params={"kind": "household"}).json()["total"] == 1


def test_household_added_to_existing_install(client):
    """Bestehende Installation (vor Haushalt): Templates/Piktogramme einmalig nachtragen, Gelöschtes nicht erneut."""
    from waidlabel.db import session_scope
    from waidlabel.models import Setting, Template
    from waidlabel.seed import seed

    with session_scope() as db:
        for t in db.query(Template).filter(Template.kind == "household"):
            db.delete(t)
        pics = db.get(Setting, "assets_pictograms")
        pics.value = [p for p in pics.value if "kinds" not in p]
        db.delete(db.get(Setting, "seeded"))
        db.commit()
        added = seed(db)
    assert added["templates"] == 2 and added["pictograms"] > 20
    assert len(client.get("/api/templates", params={"kind": "household"}).json()) == 2

    tpl = client.get("/api/templates", params={"kind": "household"}).json()[0]
    client.delete(f"/api/templates/{tpl['id']}")
    with session_scope() as db:
        assert "templates" not in seed(db)
    assert len(client.get("/api/templates", params={"kind": "household"}).json()) == 1


def test_master_restore_defaults(client):
    styles = client.get("/api/master/sausage_style").json()
    client.put(f"/api/master/sausage_style/{styles[0]['id']}", json={"name": "Geändert", "recipe": [{"name": "x", "grams": 1}]})
    client.post("/api/master/sausage_style", json={"name": "Eigene", "recipe": [{"name": "y"}]})
    restored = client.post("/api/master/sausage_style/restore-defaults").json()
    names = [s["name"] for s in restored]
    assert "Geändert" not in names and "Eigene" not in names and names[0] == "Merguez"
    assert all(s["recipe"] for s in restored)


def test_pictograms_restore_defaults(client):
    client.put("/api/assets/pictograms", json=[{"name": "x", "data": "data:,"}])
    restored = client.post("/api/assets/pictograms/restore-defaults").json()
    reh = next(p for p in restored if p["name"] == "Reh")
    assert "Rehbock" in reh["keywords"]
    assert len(client.get("/api/assets/pictograms").json()) == len(restored)


def test_thumbnail_keeps_default(client):
    t = client.get("/api/templates").json()[0]
    r = client.put(f"/api/templates/{t['id']}/thumbnail", json={"thumbnail": "data:image/jpeg;base64,AAAA"})
    assert r.status_code == 204
    after = client.get(f"/api/templates/{t['id']}").json()
    assert after["thumbnail"] == "data:image/jpeg;base64,AAAA" and after["is_default"] is True
    assert client.put(f"/api/templates/{t['id']}/thumbnail", json={"thumbnail": "javascript:x"}).status_code == 422


def test_master_delete_many(client):
    items = client.get("/api/master/cut").json()
    ids = [i["id"] for i in items[:3]]
    other = client.get("/api/master/species").json()[0]["id"]
    assert client.post("/api/master/cut/delete", json={"ids": ids + [other]}).status_code == 204
    left = [i["id"] for i in client.get("/api/master/cut", params={"include_inactive": True}).json()]
    assert not set(ids) & set(left) and len(left) == len(items) - 3
    # fremde Art wird nicht gelöscht
    assert other in [i["id"] for i in client.get("/api/master/species").json()]


def test_recipe_validation(client):
    r = client.post("/api/master/sausage_style", json={"name": "Neu", "recipe": [{"name": "Reh", "grams": -5}]})
    assert r.status_code == 422
    r = client.post("/api/master/sausage_style", json={"name": "Neu", "recipe": [{"name": "Reh", "grams": 700}, {"name": "Salz"}]})
    recipe = r.json()["recipe"]
    assert [(x["name"], x["grams"], x["show_percent"], x["label_group"]) for x in recipe] == [
        ("Reh", 700, True, None), ("Salz", None, True, None)]
    r = client.post("/api/master/sausage_style", json={"name": "X", "recipe": [{"name": "Speck", "fat_percent": 120}]})
    assert r.status_code == 422


def test_migration_text_to_recipe(tmp_path):
    """0001 → 0002: Zutatentext wird zum Rezept (Prozent → g je kg), Spalte ingredients entfällt."""
    import sqlite3

    from alembic import command
    from alembic.config import Config

    db = tmp_path / "m.db"
    cfg = Config()
    cfg.set_main_option("script_location", "waidlabel/migrations")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    command.upgrade(cfg, "0001")
    con = sqlite3.connect(db)
    con.execute(
        "INSERT INTO master_items (kind, name, sort, active, ingredients) VALUES "
        "('sausage_style', 'Käse', 0, 1, '50% {sorte}, 15% Emmentaler (Milch), Gewürze (Majoran, Kümmel)')"
    )
    con.commit()
    con.close()
    command.upgrade(cfg, "head")
    con = sqlite3.connect(db)
    recipe = json.loads(con.execute("SELECT recipe FROM master_items WHERE name = 'Käse'").fetchone()[0])
    assert recipe == [
        {"name": "{sorte}", "grams": 500.0},
        {"name": "Emmentaler (Milch)", "grams": 150.0},
        {"name": "Gewürze (Majoran, Kümmel)", "grams": None},
    ]
    cols = [r[1] for r in con.execute("PRAGMA table_info(master_items)")]
    assert "ingredients" not in cols and "recipe" in cols


def test_migration_house_recipes(tmp_path):
    """0002 → 0003: Hausrezepte kommen vor die bestehenden Zubereitungen, vorhandene Namen bleiben unberührt;
    eine leere Datenbank bleibt leer (der Seed legt dort alles an)."""
    import sqlite3

    from alembic import command
    from alembic.config import Config

    def cfg_for(db):
        cfg = Config()
        cfg.set_main_option("script_location", "waidlabel/migrations")
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
        return cfg

    db = tmp_path / "m.db"
    cfg = cfg_for(db)
    command.upgrade(cfg, "0002")
    con = sqlite3.connect(db)
    con.execute("INSERT INTO master_items (kind, name, sort, active, recipe) VALUES "
                "('sausage_style', 'Klassisch', 0, 1, NULL), ('sausage_style', 'Gyros', 10, 1, '[]')")
    con.commit()
    con.close()
    command.upgrade(cfg, "head")
    con = sqlite3.connect(db)
    rows = con.execute("SELECT name, recipe FROM master_items WHERE kind = 'sausage_style' ORDER BY sort").fetchall()
    assert [r[0] for r in rows] == ["Merguez", "Nürnberger", "Feuerwurst", "Klassisch", "Gyros"]
    assert rows[-1][1] == "[]"
    merguez = json.loads(rows[0][1])
    assert merguez[0] == {"name": "{sorte}", "grams": 695.8, "show_percent": True, "label_group": None,
                          "fat_percent": None}
    assert round(sum(r["grams"] for r in merguez), 1) == 1000

    empty = tmp_path / "e.db"
    command.upgrade(cfg_for(empty), "head")
    assert sqlite3.connect(empty).execute("SELECT count(*) FROM master_items").fetchone()[0] == 0


def test_migration_fat_cheese(tmp_path):
    """0003 → 0004: Rückenfett 85 → 100 % Fett (eigene Werte bleiben), Käse der Hausrezepte ohne „(Milch)“."""
    import sqlite3

    from alembic import command
    from alembic.config import Config

    db = tmp_path / "m.db"
    cfg = Config()
    cfg.set_main_option("script_location", "waidlabel/migrations")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    command.upgrade(cfg, "0002")
    con = sqlite3.connect(db)
    own = json.dumps([{"name": "Schweinerückenspeck", "grams": 300, "fat_percent": 90},
                      {"name": "Gouda (Milch)", "grams": 100}])
    con.execute("INSERT INTO master_items (kind, name, sort, active, recipe) VALUES "
                "('sausage_style', 'Eigene', 0, 1, :r)", {"r": own})
    con.commit()
    con.close()
    command.upgrade(cfg, "0003")
    command.upgrade(cfg, "head")
    con = sqlite3.connect(db)
    recipes = {n: json.loads(r) for n, r in con.execute("SELECT name, recipe FROM master_items")}
    assert recipes["Eigene"] == json.loads(own)
    gyros = {r["name"]: r for r in recipes["Gyros"]}
    assert gyros["Schweinerückenfett"]["fat_percent"] == 100
    assert "Cheddar" in gyros and "Cheddar (Milch)" not in gyros
