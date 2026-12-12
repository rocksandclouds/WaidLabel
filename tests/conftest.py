import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("WAIDLABEL_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("WAIDLABEL_FRONTEND_DIR", str(tmp_path / "dist"))
    from waidlabel import config, db
    from waidlabel.cli import main

    config.get_settings.cache_clear()
    db.reset_engine()
    main(["init"])
    from waidlabel.web.app import create_app

    with TestClient(create_app()) as c:
        yield c
    db.reset_engine()
    config.get_settings.cache_clear()
