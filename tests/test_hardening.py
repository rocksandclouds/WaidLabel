"""Angriffe angemeldeter Benutzer und aus dem Netz"""
import json

import pytest
from conftest import ORIGIN, add_login
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from test_sharing import ANIMAL, JPG

BAD = ["NaN", "Infinity", "-Infinity", "1e999", "9" * 30, "9" * 5000, '"\\ud800"']
LABEL = {"canvas": {"objects": []}, "label": {"size": {"width": 400, "height": 240}}}


@pytest.fixture
def evil(app):
    # Fehler als Antwort 500 statt als Ausnahme
    with TestClient(app, base_url=ORIGIN, raise_server_exceptions=False) as c:
        # als Administrator, sonst endet das Schreiben gemeinsamer Daten schon an der Berechtigung
        add_login(c, "eve", "admin")
        yield c


def test_every_route_reads_json_safely(app):
    from waidlabel.web import (
        routes_assets, routes_auth, routes_backup, routes_history, routes_master, routes_settings, routes_stock, routes_templates,
    )
    from waidlabel.web.safejson import SafeRoute

    for module in (
        routes_assets, routes_auth, routes_backup, routes_history, routes_master, routes_settings, routes_stock, routes_templates,
    ):
        routes = [r for r in module.router.routes if isinstance(r, APIRoute)]
        assert routes and all(isinstance(r, SafeRoute) for r in routes), module.__name__


@pytest.mark.parametrize("bad", BAD, ids=lambda b: b[:10])
@pytest.mark.parametrize(("method", "url", "body"), [
    ("POST", "/api/templates", {"name": "x", "label": {**LABEL, "label": {**LABEL["label"], "dpmm": "@"}}}),
    ("POST", "/api/templates", {"name": "x", "label": {**LABEL, "canvas": {"objects": [], "x": "@"}}}),
    ("POST", "/api/history", {"kind": "meat", "data": {"a": "@"}, "label_count": 1}),
    ("PUT", "/api/settings", {"print_defaults": {"a": "@"}}),
    ("PUT", "/api/assets/icons", [{"name": "a", "data": "b", "x": "@"}]),
    ("POST", "/api/master/species", {"name": "x", "sort": "@"}),
])
def test_unstorable_values(evil, method, url, body, bad):
    """Sonst ist die Liste danach für alle kaputt"""
    r = evil.request(method, url, content=json.dumps(body).replace('"@"', bad), headers={"content-type": "application/json"})
    assert r.status_code == 422
    for path in ("templates", "history", "settings", "assets/icons", "master/species"):
        assert evil.get(f"/api/{path}").status_code == 200


def test_odd_but_valid_json(evil):
    r = evil.post("/api/master/species", content=r'{"name": "Reh 🦌", "sort": 5}', headers={"content-type": "application/json"})
    assert r.status_code == 201 and r.json()["name"] == "Reh 🦌"
    deep = "[" * 200_000 + "]" * 200_000
    assert evil.put("/api/assets/icons", content=deep, headers={"content-type": "application/json"}).status_code == 422
    assert evil.post("/api/master/species", content="{kaputt", headers={"content-type": "application/json"}).status_code == 422


def test_huge_numbers_in_address(evil):
    for url in (f"/api/templates/{'9' * 30}", f"/api/history?offset={'9' * 30}", f"/api/stock?batch_id={'9' * 30}"):
        assert evil.get(url).status_code == 422, url


def test_dangling_reference(evil):
    body = {"kind": "meat", "data": {}, "label_count": 1, "template_id": 9999}
    assert evil.post("/api/history", json=body).status_code == 409


def test_template_limits(evil):
    def post(**label):
        return evil.post("/api/templates", json={"name": "x", "label": {**LABEL, **label}}).status_code

    assert post() == 201
    assert post(label={"size": {"width": "400", "height": 240}}) == 422
    assert post(label={"size": {"width": 1e9, "height": 240}}) == 422
    assert post(label={**LABEL["label"], "dpmm": 0.0001}) == 422
    assert post(thumbnailBase64="https://evil.example/x.png") == 422
    assert post(thumbnailBase64={"a": 1}) == 422


def test_plain_cookie_only_without_https(app):
    """Eine andere Subdomain könnte das ungeschützte Cookie setzen und jemanden in ein fremdes Konto locken"""
    with TestClient(app, base_url=ORIGIN) as c:
        add_login(c, "eve")
        plain = {"cookie": c.headers["cookie"].replace("__Host-", "")}
        assert c.get("/api/auth/state", headers=plain).json()["user"] is None
        assert c.get("/api/stock", headers=plain).status_code == 401
        assert c.get(f"http://{ORIGIN.split('//')[1]}/api/stock", headers=plain).status_code == 200


def test_hsts_only_with_https(client):
    assert "max-age" in client.get("/api/health").headers["strict-transport-security"]
    assert "strict-transport-security" not in client.get("http://waid.example.de/api/health").headers


def test_public_url_needs_confirmation(client):
    from sqlalchemy import text

    from waidlabel.db import session_scope

    assert client.put("/api/settings", json={"public_url": ORIGIN}).status_code == 200
    with session_scope() as db:
        db.execute(text("UPDATE login_sessions SET confirmed = 0"))
        db.commit()
    r = client.put("/api/settings", json={"public_url": "https://evil.example"})
    assert r.status_code == 403 and r.headers["x-waidlabel-confirm"] == "1"
    # die übrigen Einstellungen gehen weiter ohne
    assert client.put("/api/settings", json={"public_url": ORIGIN, "batch_start": 3}).status_code == 200


def test_photo_limits(member, monkeypatch):
    from waidlabel import photos
    from waidlabel.web import routes_stock

    url = f"/api/animals/{member.post('/api/animals', json=ANIMAL).json()['id']}/photos"
    monkeypatch.setattr(routes_stock, "MAX_PHOTOS", 2)
    assert [member.post(url, json={"image": JPG, "thumb": JPG}).status_code for _ in range(3)] == [201, 201, 409]
    monkeypatch.setattr(routes_stock, "MAX_PHOTOS", 9)
    monkeypatch.setattr(photos, "MIN_FREE", 10**18)
    assert member.post(url, json={"image": JPG, "thumb": JPG}).status_code == 507
