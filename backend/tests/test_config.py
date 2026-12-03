from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings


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
