import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("FACTORYFLOW_DEMO", "1")

from app import database  # noqa: E402
from app.cli import rebuild  # noqa: E402

# A fixed date keeps the benchmark deterministic (opening balances are dated the 1st of the previous month).
TODAY = date(2026, 11, 20)


@pytest.fixture()
def fresh_db(tmp_path):
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    database.rebind(url)
    rebuild(with_history=False, today=TODAY)
    yield database
    database.engine.dispose()


@pytest.fixture()
def db(fresh_db):
    s = database.SessionLocal()
    yield s
    s.rollback()
    s.close()


@pytest.fixture()
def client(fresh_db):
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c


def login(client, username, password):
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture()
def auth(client):
    creds = {"owner": "owner123", "admin": "admin123", "salesman.a": "sales123", "salesman.b": "sales123",
             "production": "prod123", "auditor": "audit123"}
    return {u: login(client, u, p) for u, p in creds.items()}
