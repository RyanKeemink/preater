import os
import secrets
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

test_db_dir = Path(tempfile.mkdtemp(prefix="praeter-solar-tests-"))
os.environ["DATABASE_PATH"] = str(test_db_dir / "solar-test.db")
os.environ["DATABASE_URL"] = ""
os.environ["COOKIE_SECURE"] = "false"
os.environ["SESSION_TTL_SECONDS"] = "3600"
os.environ["SESSION_HASH_KEY"] = secrets.token_hex(32)

from app.auth import clear_auth_rate_limits  # noqa: E402
from app.database import SessionLocal, initialize_database  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Session, Site, User  # noqa: E402


@pytest.fixture(autouse=True)
def clear_application_data():
    initialize_database()
    with SessionLocal() as db:
        db.query(Session).delete()
        db.query(Site).delete()
        db.query(User).delete()
        db.commit()
    clear_auth_rate_limits()
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
