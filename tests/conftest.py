import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

os.environ["SEEDTRIAL_DB"] = str(ROOT / "data" / "test_seedtrial.db")
os.environ["SEEDTRIAL_STATIC"] = str(ROOT / "frontend")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db = tmp_path / "t.db"
    monkeypatch.setenv("SEEDTRIAL_DB", str(db))
    import db as dbmod
    import app as appmod

    dbmod.DB_PATH = db
    dbmod.init_db(force=True)
    with TestClient(appmod.app) as c:
        yield c


@pytest.fixture()
def token(client):
    r = client.post("/api/auth/login", json={"username": "dispatcher", "password": "seedtrial"})
    assert r.status_code == 200
    return r.json()["token"]


@pytest.fixture()
def auth(token):
    return {"Authorization": f"Bearer {token}"}
