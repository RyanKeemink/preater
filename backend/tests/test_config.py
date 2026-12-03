from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine

from app.config import Settings
from app.database import _normalize_database_url


def test_settings_require_all_security_sensitive_values(monkeypatch):
    monkeypatch.delenv("SESSION_HASH_KEY", raising=False)
    with pytest.raises(ValidationError) as error:
        Settings(
            _env_file=None,
            database_path=Path("solar.db"),
            session_ttl_seconds=3600,
            cookie_secure=False,
        )

    assert "session_hash_key" in str(error.value)


def test_settings_reject_a_weak_session_hash_key():
    with pytest.raises(ValidationError, match="64 characters"):
        Settings(
            _env_file=None,
            database_path=Path("solar.db"),
            session_hash_key="not-a-secure-key",
            session_ttl_seconds=3600,
            cookie_secure=False,
        )


@pytest.mark.parametrize("scheme", ["postgres://", "postgresql://"])
def test_neon_database_url_uses_psycopg_driver(scheme):
    url = _normalize_database_url(f"{scheme}user:password@ep-example.neon.tech/app?sslmode=require")

    assert url.drivername == "postgresql+psycopg"
    assert url.query["sslmode"] == "require"
    engine = create_engine(url)
    assert engine.dialect.name == "postgresql"
    engine.dispose()


def test_settings_reject_non_postgresql_database_url():
    with pytest.raises(ValidationError, match="DATABASE_URL must use PostgreSQL"):
        Settings(
            _env_file=None,
            database_path=Path("solar.db"),
            database_url="mysql://localhost/app",
            session_hash_key="a" * 64,
            session_ttl_seconds=3600,
            cookie_secure=False,
        )
