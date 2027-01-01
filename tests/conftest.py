import pytest
from fastapi.testclient import TestClient

ORIGIN = "https://waid.example.de"
HEADERS = {"X-WaidLabel": "1", "Origin": ORIGIN}


def add_login(client, username, role="user"):
    """Benutzer samt Sitzung direkt anlegen und die Anfragen des Clients damit ausstatten"""
    from waidlabel import auth
    from waidlabel.db import session_scope

    with session_scope() as db:
        user = auth.create_user(db, username, username.title(), role)
        token = auth.start_session(db, user, "testclient", "pytest")
        db.commit()
        client.headers.update({**HEADERS, "Cookie": f"__Host-waidlabel={token}"})
        return user.id


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("WAIDLABEL_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("WAIDLABEL_FRONTEND_DIR", str(tmp_path / "dist"))
    from waidlabel import auth, config, db
    from waidlabel.cli import main

    config.get_settings.cache_clear()
    db.reset_engine()
    auth.by_ip.reset()
    auth.by_name.reset()
    main(["init"])
    from waidlabel.web.app import create_app

    yield create_app()
    db.reset_engine()
    config.get_settings.cache_clear()


@pytest.fixture
def anon(app):
    """ohne Anmeldung, wie ein Browser auf der WaidLabel-Seite"""
    with TestClient(app, base_url=ORIGIN, headers=HEADERS) as c:
        yield c


@pytest.fixture
def client(app):
    """angemeldeter Administrator"""
    with TestClient(app, base_url=ORIGIN) as c:
        add_login(c, "chef", "admin")
        yield c


@pytest.fixture
def member(app):
    """angemeldeter Benutzer ohne Verwaltungsrechte"""
    with TestClient(app, base_url=ORIGIN) as c:
        add_login(c, "max")
        yield c
