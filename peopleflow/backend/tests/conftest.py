"""Pytest fixtures for isolated SQLite in-memory/temp database and FastAPI TestClient."""

import os
import tempfile
from typing import Dict

import pytest
from fastapi.testclient import TestClient

os.environ["APP_ENV"] = "test"
os.environ["AI_PROVIDER"] = "mock"

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"

from app.core.database import SessionLocal, engine
from app.main import app
from app.models import Base
from app.services.seed_service import DEMO_PASSWORD, seed_database


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield
    engine.dispose()
    try:
        os.unlink(_tmp_db.name)
    except OSError:
        pass


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_headers(client: TestClient):
    def _headers(email: str) -> Dict[str, str]:
        resp = client.post("/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD})
        assert resp.status_code == 200, resp.text
        token = resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}
    return _headers
