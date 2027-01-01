import hashlib
import io
import json
import re
import secrets
import sqlite3
import struct
import zipfile

import cbor2
import pytest
from conftest import HEADERS, ORIGIN, add_login
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from webauthn.helpers import bytes_to_base64url as b64

from waidlabel import auth

PASSWORD = "Rehbock im Morgenlicht"


class Key:
    """Passkey in Software"""

    def __init__(self, origin=ORIGIN, rp_id="waid.example.de", verified=True):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.id, self.count, self.origin, self.rp_id, self.verified = secrets.token_bytes(16), 0, origin, rp_id, verified

    def _data(self, flags, extra=b""):
        self.count += 1
        flags |= 1 | (4 if self.verified else 0)
        return hashlib.sha256(self.rp_id.encode()).digest() + bytes([flags]) + struct.pack(">I", self.count) + extra

    def _client(self, kind, options):
        return json.dumps({"type": kind, "challenge": options["challenge"], "origin": self.origin}).encode()

    def create(self, options):
        n = self.key.public_key().public_numbers()
        cose = cbor2.dumps({1: 2, 3: -7, -1: 1, -2: n.x.to_bytes(32), -3: n.y.to_bytes(32)})
        data = self._data(0x40, bytes(16) + struct.pack(">H", 16) + self.id + cose)
        return {"id": b64(self.id), "rawId": b64(self.id), "type": "public-key", "response": {
            "clientDataJSON": b64(self._client("webauthn.create", options)),
            "attestationObject": b64(cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": data}))}}

    def get(self, options):
        client, data = self._client("webauthn.get", options), self._data(0)
        sig = self.key.sign(data + hashlib.sha256(client).digest(), ec.ECDSA(hashes.SHA256()))
        return {"id": b64(self.id), "rawId": b64(self.id), "type": "public-key", "response": {
            "clientDataJSON": b64(client), "authenticatorData": b64(data), "signature": b64(sig)}}


def _first_link(capsys, *args):
    from waidlabel.cli import main

    capsys.readouterr()
    assert main(["login-link", *args]) == 0
    return re.search(r"#/einladung/(\S+)", capsys.readouterr().out)[1]


def _code(secret, offset=0):
    return auth.totp_code(secret, auth.now() // 30 + offset)


def _setup_password(c, token, username="dominik", offset=-1):
    profile = {"token": token, "username": username, "display_name": username.title()}
    totp = c.post("/api/auth/link/totp", json=profile).json()
    r = c.post("/api/auth/link/password", json={
        **profile, "password": PASSWORD, "challenge": totp["challenge"], "code": _code(totp["secret"], offset)})
    return totp["secret"], r


def _login(c, code, username="dominik", password=PASSWORD):
    return c.post("/api/auth/login", json={"username": username, "password": password, "code": code})


def _passkey_login(c, key):
    o = c.post("/api/auth/passkey/options").json()
    return c.post("/api/auth/passkey", json={"challenge": o["challenge"], "credential": key.get(o["options"])})


def _add_passkey(c, key):
    o = c.post("/api/account/passkeys/options").json()
    return c.post("/api/account/passkeys", json={"challenge": o["challenge"], "credential": key.create(o["options"]), "name": "Handy"})


def _stale(client):
    """Anmeldung liegt lange zurück"""
    from sqlalchemy import update

    from waidlabel.db import session_scope
    from waidlabel.models import LoginSession

    with session_scope() as db:
        db.execute(update(LoginSession).values(confirmed=auth.now() - auth.CONFIRM_FOR - 1))
        db.commit()


# ------------------------------------------------------------------ Zugriffsschutz

PUBLIC = {
    "/api/health", "/api/auth/state", "/api/auth/login", "/api/auth/passkey/options", "/api/auth/passkey", "/api/auth/link",
    "/api/auth/link/totp", "/api/auth/link/password", "/api/auth/link/passkey/options", "/api/auth/link/passkey",
}
# gemeinsame Daten: lesen dürfen alle, ändern nur Administratoren
SHARED = ("/api/master", "/api/templates", "/api/assets")


def _routes(app):
    for r in app.routes:
        routes = [r] if isinstance(r, APIRoute) else getattr(getattr(r, "original_router", None), "routes", [])
        for route in routes:
            if isinstance(route, APIRoute) and route.path.startswith("/api/"):
                for method in route.methods:
                    yield method, route.path


def _url(path):
    return re.sub(r"\{kind\}", "species", re.sub(r"\{(?!kind)\w+\}", "1", path))


def test_every_route_needs_login(app, anon):
    routes = list(_routes(app))
    assert len(routes) > 70
    for method, path in routes:
        if path not in PUBLIC:
            assert anon.request(method, _url(path)).status_code == 401, (method, path)


def test_admin_routes(app, member):
    seen = 0
    for method, path in _routes(app):
        if path.startswith(("/api/backup", "/api/users")) or (path.startswith(SHARED) and method != "GET"):
            body = {"json": {}} if method in ("PUT", "POST", "PATCH") and "upload" not in path else {}
            r = member.request(method, _url(path), **body)
            # 422: Inhalt wird vor der Berechtigung geprüft, ausgeführt wird nichts
            assert r.status_code in (403, 422), (method, path, r.status_code)
            seen += 1
    assert seen >= 25
    assert member.get("/api/users").status_code == 403 and member.get("/api/backup/download").status_code == 403
    assert member.put("/api/settings", json={"batch_start": 3}).status_code == 403
    assert member.post("/api/backup/movements/clear", json={"areas": ["history"]}).status_code == 403
    assert member.get("/api/settings").status_code == 200 and member.get("/api/stock").status_code == 200


def test_shared_data_is_admin_only(client, member):
    label = {"canvas": {"objects": []}, "label": {"size": {"width": 400, "height": 240}}}
    item = client.get("/api/master/species").json()[0]
    tpl = client.get("/api/templates").json()[0]
    paths = ("master/species", "master/sausage_style", "templates", f"templates/{tpl['id']}", "assets/icons", "assets/pictograms")
    before = [client.get(f"/api/{p}").json() for p in paths]
    for method, path, body in (
        ("POST", "master/species", {"name": "x"}),
        ("PUT", f"master/species/{item['id']}", {"name": "x"}),
        ("DELETE", f"master/species/{item['id']}", None),
        ("POST", "master/species/delete", {"ids": [item["id"]]}),
        ("POST", "master/species/reorder", {"ids": [item["id"]]}),
        ("POST", "master/species/restore-defaults", None),
        ("POST", "templates", {"name": "x", "label": label}),
        ("PATCH", f"templates/{tpl['id']}", {"name": "x"}),
        ("PUT", f"templates/{tpl['id']}/thumbnail", {"thumbnail": "data:image/png;base64,AAAA"}),
        ("POST", f"templates/{tpl['id']}/duplicate", None),
        ("DELETE", f"templates/{tpl['id']}", None),
        ("POST", "templates/restore-defaults", None),
        ("PUT", "assets/icons", []),
        ("PUT", "assets/pictograms", []),
        ("PUT", "assets/fonts", []),
        ("POST", "assets/pictograms/restore-defaults", None),
    ):
        assert member.request(method, f"/api/{path}", json=body).status_code == 403, (method, path)
    assert [member.get(f"/api/{p}").json() for p in paths] == before


def test_no_api_docs(anon):
    for path in ("/api/docs", "/api/openapi.json", "/api/redoc"):
        assert anon.get(path).status_code == 401
    assert "version" not in anon.get("/api/health").json()


def test_csrf(client):
    body = {"species": "Reh", "harvested_on": "2026-12-29"}
    assert client.post("/api/animals", json=body, headers={"X-WaidLabel": ""}).status_code == 403
    for site in ("cross-site", "same-site"):
        assert client.post("/api/animals", json=body, headers={"Sec-Fetch-Site": site}).status_code == 403
    assert client.get("/api/animals").json() == []
    assert client.post("/api/animals", json=body, headers={"Sec-Fetch-Site": "same-origin"}).status_code == 201


def test_body_limits(anon, client):
    assert anon.post("/api/auth/login", content=b"x" * 70_000).status_code == 413
    # ohne Content-Length

    def chunks():
        for _ in range(8):
            yield b"x" * 10_000

    assert anon.post("/api/auth/login", content=chunks(), headers={"Content-Type": "application/json"}).status_code == 413
    assert client.post("/api/animals", content=b"", headers={"Content-Length": str(26 * 1024 * 1024)}).status_code == 413
    big = {"kind": "meat", "label_count": 1, "data": {"x": "y" * 300_000}}
    assert client.post("/api/history", json=big).status_code == 422


def test_headers(anon, client):
    for r in (anon.get("/"), anon.get("/api/stock"), client.get("/api/stock")):
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
        assert r.headers["x-content-type-options"] == "nosniff"
    assert client.get("/api/stock").headers["cache-control"] == "no-store"


# ------------------------------------------------------------------ Einrichten und Anmelden


def test_first_admin_with_password(anon, capsys):
    assert anon.get("/api/auth/state").json()["setup_needed"] is True
    old = _first_link(capsys)
    token = _first_link(capsys)
    assert anon.post("/api/auth/link", json={"token": old}).status_code == 404
    assert anon.post("/api/auth/link", json={"token": token}).json() == {"username": "admin", "display_name": "Administrator", "first": True}
    secret, r = _setup_password(anon, token)
    codes = r.json()["recovery_codes"]
    assert r.status_code == 200 and len(codes) == 10
    cookie = r.headers["set-cookie"]
    assert "__Host-waidlabel=" in cookie and all(x in cookie for x in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"))
    me = anon.get("/api/auth/state").json()
    assert me["setup_needed"] is False and me["user"]["username"] == "dominik" and me["user"]["role"] == "admin"
    # Link gilt nur einmal, der Befehl --first macht jetzt nichts mehr
    assert anon.post("/api/auth/link", json={"token": token}).status_code == 404
    from waidlabel.cli import main
    capsys.readouterr()
    assert main(["login-link", "--first"]) == 0 and capsys.readouterr().out == ""

    assert anon.post("/api/auth/logout").status_code == 204
    assert anon.get("/api/stock").status_code == 401
    # der beim Einrichten verwendete Code gilt nicht noch einmal
    assert _login(anon, _code(secret, -1)).status_code == 401
    assert _login(anon, _code(secret), password="falsch" * 3).status_code == 401
    good = _code(secret)
    r = _login(anon, good)
    assert r.status_code == 200 and anon.get("/api/stock").status_code == 200
    assert _login(anon, good).status_code == 401
    # Wiederherstellungscode: einmal, Schreibweise egal
    assert _login(anon, codes[0].lower().replace("-", " ")).status_code == 200
    assert _login(anon, codes[0]).status_code == 401
    assert anon.get("/api/account").json()["recovery_left"] == 9
    actions = [e["action"] for e in anon.get("/api/users/events").json()]
    assert actions.count("login_failed") == 4


def test_same_error_for_unknown_user(anon, capsys):
    _setup_password(anon, _first_link(capsys))
    a, b = _login(anon, "000000", password="x"), _login(anon, "000000", username="niemand")
    assert (a.status_code, a.json()) == (b.status_code, b.json()) == (401, a.json())


def test_password_rules(anon, capsys):
    token = _first_link(capsys)
    profile = {"token": token, "username": "dominik", "display_name": "D"}
    totp = anon.post("/api/auth/link/totp", json=profile).json()
    body = {**profile, "challenge": totp["challenge"], "code": _code(totp["secret"])}
    for bad in ("kurz", "aaaaaaaaaaaaaaaa", "dominik-dominik"):
        assert anon.post("/api/auth/link/password", json={**body, "password": bad}).status_code == 422
    assert anon.post("/api/auth/link/password", json={**body, "password": PASSWORD, "code": "000"}).status_code == 422
    # Fehler verbrauchen den Link nicht
    assert anon.post("/api/auth/link/password", json={**body, "password": PASSWORD}).status_code == 200


def test_passkey_only(anon, capsys):
    token, key = _first_link(capsys), Key()
    profile = {"token": token, "username": "dominik", "display_name": "D"}
    o = anon.post("/api/auth/link/passkey/options", json=profile).json()
    assert o["options"]["authenticatorSelection"]["userVerification"] == "required"
    r = anon.post("/api/auth/link/passkey", json={**profile, "challenge": o["challenge"], "credential": key.create(o["options"])})
    assert r.status_code == 200, r.text
    # die Adresse steht ab jetzt fest
    assert anon.get("/api/settings").json()["public_url"] == ORIGIN
    anon.post("/api/auth/logout")
    assert _passkey_login(anon, key).status_code == 200
    # einziger Zugang bleibt
    pk = anon.get("/api/account").json()["passkeys"][0]["id"]
    assert anon.delete(f"/api/account/passkeys/{pk}").status_code == 409


def test_passkey_rejections(client, anon):
    client.put("/api/settings", json={"public_url": ORIGIN})
    key = Key()
    assert _add_passkey(client, key).status_code == 204
    # ohne PIN/Biometrie, von fremder Adresse, falscher Schlüssel, doppelte Antwort
    assert _add_passkey(client, Key(verified=False)).status_code == 422
    assert _add_passkey(client, Key(origin="https://evil.example")).status_code == 422
    fake = Key()
    fake.id = key.id
    assert _passkey_login(anon, fake).status_code == 401
    key.verified = False
    assert _passkey_login(anon, key).status_code == 401
    key.verified = True
    o = anon.post("/api/auth/passkey/options").json()
    body = {"challenge": o["challenge"], "credential": key.get(o["options"])}
    assert anon.post("/api/auth/passkey", json=body).status_code == 200
    assert anon.post("/api/auth/passkey", json=body).status_code == 401
    assert anon.post("/api/auth/passkey", json={**body, "credential": {"id": 5}}).status_code == 401
    # unter anderer Adresse gibt es keine Anfrage
    assert anon.post("/api/auth/passkey/options", headers={"Origin": "http://192.168.1.5:8080"}).status_code == 422


def test_lockout(anon, capsys):
    key = Key()
    secret, _ = _setup_password(anon, _first_link(capsys))
    anon.put("/api/settings", json={"public_url": ORIGIN})
    assert _add_passkey(anon, key).status_code == 204
    anon.post("/api/auth/logout")
    for _ in range(20):
        assert _login(anon, "000000").status_code == 401
    assert _login(anon, _code(secret)).status_code == 429
    # Passkeys sperrt niemand über den Benutzernamen aus
    assert _passkey_login(anon, key).status_code == 200


def test_limit_per_sender():
    limit = auth.Limiter(3)
    for _ in range(3):
        limit.hit("a")
    with pytest.raises(auth.TooManyAttempts):
        limit.hit("a")
    limit.hit("b")
    assert auth.ip_key("2001:db8::1") == auth.ip_key("2001:db8::ffff") != auth.ip_key("2001:db8:1::1")


def test_totp_rfc6238():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert auth.totp_code(secret, 59 // 30) == "287082"
    assert auth.totp_code(secret, 1111111109 // 30) == "081804"


# ------------------------------------------------------------------ Sitzungen, Bestätigung, Benutzer


def test_sessions(client, app):
    other = TestClient(app, base_url=ORIGIN)
    from waidlabel.db import session_scope
    from waidlabel.models import User

    with session_scope() as db:
        user = db.query(User).one()
        token = auth.start_session(db, user, "1.2.3.4", "Handy")
        db.commit()
    other.headers.update({**HEADERS, "Cookie": f"__Host-waidlabel={token}"})
    assert other.get("/api/stock").status_code == 200
    sessions = client.get("/api/account").json()["sessions"]
    assert [s["current"] for s in sorted(sessions, key=lambda s: s["id"])] == [True, False]
    assert client.post("/api/account/sessions/end-others").status_code == 204
    assert other.get("/api/stock").status_code == 401 and client.get("/api/stock").status_code == 200


def test_session_expires(client):
    from sqlalchemy import update

    from waidlabel.db import session_scope
    from waidlabel.models import LoginSession

    with session_scope() as db:
        db.execute(update(LoginSession).values(seen=auth.now() - auth.SESSION_IDLE - 1))
        db.commit()
    assert client.get("/api/stock").status_code == 401


def test_confirm(anon, capsys):
    secret, _ = _setup_password(anon, _first_link(capsys))
    assert anon.get("/api/auth/fresh").status_code == 204
    _stale(anon)
    r = anon.get("/api/backup/download")
    assert r.status_code == 403 and r.headers["x-waidlabel-confirm"] == "1"
    assert anon.post("/api/users", json={"username": "max", "display_name": "Max"}).status_code == 403
    assert anon.post("/api/auth/confirm", json={"password": PASSWORD, "code": "000000"}).status_code == 422
    assert anon.post("/api/auth/confirm", json={"password": PASSWORD, "code": _code(secret)}).status_code == 204
    assert anon.get("/api/backup/download").status_code == 200


def test_invite_and_reset(client, anon):
    r = client.post("/api/users", json={"username": " Max ", "display_name": "Max"})
    assert r.status_code == 201 and r.json()["user"]["username"] == "max"
    assert client.post("/api/users", json={"username": "max", "display_name": "M"}).status_code == 409
    uid = r.json()["user"]["id"]
    # fremder Name lässt sich nicht übernehmen
    _, bad = _setup_password(anon, r.json()["link"]["token"], "chef")
    assert bad.status_code == 409
    secret, ok = _setup_password(anon, r.json()["link"]["token"], "moritz")
    assert ok.status_code == 200 and anon.get("/api/users").status_code == 403
    # Zurücksetzen: bisheriger Zugang gilt bis zum Einlösen, der Name bleibt
    token = client.post(f"/api/users/{uid}/link").json()["token"]
    assert anon.get("/api/stock").status_code == 200
    fresh = TestClient(anon.app, base_url=ORIGIN, headers=HEADERS)
    new_secret, ok = _setup_password(fresh, token, "egal")
    assert ok.status_code == 200 and fresh.get("/api/auth/state").json()["user"]["username"] == "moritz"
    assert anon.get("/api/stock").status_code == 401
    assert _login(anon, _code(secret), "moritz").status_code == 401
    assert _login(anon, _code(new_secret), "moritz").status_code == 200
    # Sperren beendet die Sitzungen sofort
    assert client.patch(f"/api/users/{uid}", json={"active": False}).json()["active"] is False
    assert anon.get("/api/stock").status_code == 401 and _login(anon, _code(new_secret, 1), "moritz").status_code == 401
    assert client.post(f"/api/users/{uid}/link").status_code == 409
    assert client.delete(f"/api/users/{uid}").status_code == 204


def test_last_admin_stays(client):
    me = client.get("/api/auth/state").json()["user"]["id"]
    for patch in ({"role": "user"}, {"active": False}):
        assert client.patch(f"/api/users/{me}", json=patch).status_code == 409
    # ein nur eingeladener Administrator zählt nicht
    client.post("/api/users", json={"username": "neu", "display_name": "Neu", "role": "admin"})
    assert client.patch(f"/api/users/{me}", json={"role": "user"}).status_code == 409
    assert client.delete(f"/api/users/{me}").status_code == 409


def test_untrusted_proxy_hint(client):
    assert client.get("/api/auth/state").json()["untrusted_proxy"] is None
    r = client.get("/api/auth/state", headers={"X-Forwarded-For": "203.0.113.7"})
    assert r.json()["untrusted_proxy"] == "testclient"


# ------------------------------------------------------------------ Sicherungen

OCTET = {"Content-Type": "application/octet-stream"}


def _dump(data):
    return zipfile.ZipFile(io.BytesIO(data)).read("waidlabel.db")


def test_download_has_no_credentials(anon, capsys, tmp_path):
    secret, _ = _setup_password(anon, _first_link(capsys))
    db = _dump(anon.get("/api/backup/download").content)
    assert b"dominik" in db
    assert secret.encode() not in db and b"argon2" not in db
    from waidlabel.backup import run_backup
    assert run_backup().stat().st_mode & 0o077 == 0


def test_restore_keeps_logins(client, anon):
    data = client.get("/api/backup/download").content
    client.put("/api/settings", json={"public_url": ORIGIN})
    key = Key()
    assert _add_passkey(client, key).status_code == 204
    invited = client.post("/api/users", json={"username": "max", "display_name": "Max"}).json()["user"]["id"]
    assert client.post("/api/backup/upload", content=data, headers=OCTET).status_code == 200
    # Sitzung, Passkey, Adresse und neue Benutzer überstehen die ältere Sicherung
    assert client.get("/api/settings").json()["public_url"] == ORIGIN
    assert invited in [u["id"] for u in client.get("/api/users").json()]
    assert _passkey_login(anon, key).status_code == 200


def test_restore_foreign_users(client, tmp_path):
    """Sicherung von einem anderen Server: gleicher Name übernimmt die Daten, andere Benutzer bleiben gesperrt"""
    data = client.get("/api/backup/download").content
    path = tmp_path / "foreign.db"
    path.write_bytes(_dump(data))
    con = sqlite3.connect(path)
    con.execute("UPDATE users SET id = 'alteid'")
    con.execute("INSERT INTO users SELECT 'boese', 'eve', 'Eve', 'admin', 1, created_at, 1 FROM users")
    con.execute("INSERT INTO login_sessions VALUES (77, ?, 'boese', ?, ?, ?, '', '')",
                (auth.digest("eve-token"), auth.now(), auth.now(), auth.now()))
    con.commit()
    con.close()
    assert client.post("/api/backup/upload", content=path.read_bytes(), headers=OCTET).status_code == 200
    users = {u["username"]: u for u in client.get("/api/users").json()}
    assert users["chef"]["id"] == "alteid" and users["chef"]["active"] is True
    assert users["eve"]["active"] is False
    assert client.get("/api/stock", headers={"Cookie": "__Host-waidlabel=eve-token"}).status_code == 401


def test_restore_before_users(client, tmp_path):
    """Sicherung aus 1.x ohne Benutzer hebelt den Login nicht aus"""
    from alembic import command
    from alembic.config import Config

    path = tmp_path / "alt.db"
    cfg = Config()
    cfg.set_main_option("script_location", "waidlabel/migrations")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    command.upgrade(cfg, "0008")
    con = sqlite3.connect(path)
    con.execute("INSERT INTO animals (species, animal_type, harvested_on, hunter, place, created_at)"
                " VALUES ('Reh', '', '2026-12-01', '', '', '2026-12-01')")
    con.commit()
    con.close()
    assert client.post("/api/backup/upload", content=path.read_bytes(), headers=OCTET).status_code == 200
    assert len(client.get("/api/animals").json()) == 1
    assert client.get("/api/auth/state").json()["setup_needed"] is False
    con = sqlite3.connect(path)
    con.execute("CREATE TRIGGER t AFTER INSERT ON animals BEGIN DELETE FROM animals; END")
    con.commit()
    con.close()
    assert client.post("/api/backup/upload", content=path.read_bytes(), headers=OCTET).status_code == 422


def test_member_fixture_is_separate(client, member):
    assert add_login(TestClient(client.app), "dritter") != client.get("/api/auth/state").json()["user"]["id"]
    assert member.get("/api/auth/state").json()["user"]["role"] == "user"


def test_set_url(app, client):
    from waidlabel.cli import main

    assert main(["set-url", "https://Label.example.com/#/x"]) == 0
    assert client.get("/api/settings").json()["public_url"] == "https://label.example.com"
    for bad in ("http://label.example.com", "label.example.com", ""):
        assert main(["set-url", bad]) == 1
    assert client.get("/api/settings").json()["public_url"] == "https://label.example.com"
