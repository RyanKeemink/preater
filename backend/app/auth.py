import hmac
import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hmac import compare_digest

from fastapi import Depends, Header, HTTPException, Request, Response
from pwdlib import PasswordHash
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.config import settings
from app.constants import (
    MAX_AUTH_ATTEMPTS,
    SESSION_TOKEN_ENTROPY_BYTES,
    TOKEN_DIGEST_ALGORITHM,
)
from app.database import get_db
from app.models import Session, User

SESSION_COOKIE_NAME = "solar_session"
SESSION_HASH_KEY: SecretStr = settings.session_hash_key
PASSWORD_HASHER = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = PASSWORD_HASHER.hash("not-a-real-user-password")
_rate_lock = threading.Lock()
_rate_attempts: dict[tuple[str, str], int] = {}


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: Session


def _digest(token: str) -> str:
    """Return a keyed digest of a session or CSRF token.

    Args:
        token: Raw high-entropy token received from a client.

    Returns:
        Hexadecimal HMAC-SHA256 digest for database storage and comparison.
    """
    return hmac.new(
        SESSION_HASH_KEY.get_secret_value().encode("utf-8"),
        token.encode("utf-8"),
        TOKEN_DIGEST_ALGORITHM,
    ).hexdigest()


def clear_auth_rate_limits() -> None:
    """Clear in-memory authentication counters, primarily for isolated tests."""
    with _rate_lock:
        _rate_attempts.clear()


def allow_auth_attempt(request: Request, action: str) -> bool:
    """Record an auth attempt and return whether the client remains under the limit.

    Args:
        request: Incoming request used to identify the remote address.
        action: Authentication operation, such as ``login`` or ``register``.

    Returns:
        True when this attempt is allowed; otherwise False.
    """
    address = request.client.host if request.client else "unknown"
    key = (address, action)
    with _rate_lock:
        attempts = _rate_attempts.get(key, 0)
        if attempts >= MAX_AUTH_ATTEMPTS:
            return False
        _rate_attempts[key] = attempts + 1
        return True


def reset_auth_attempts(request: Request, action: str) -> None:
    """Remove an authentication counter after a successful operation.

    Args:
        request: Incoming request used to identify the remote address.
        action: Authentication operation whose counter should be reset.
    """
    address = request.client.host if request.client else "unknown"
    with _rate_lock:
        _rate_attempts.pop((address, action), None)


def hash_password(password: str) -> str:
    """Hash a plaintext password using the configured Argon2id password hasher.

    Args:
        password: User-supplied password to hash.

    Returns:
        Encoded Argon2id hash suitable for database storage.
    """
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Check a password against its stored Argon2id hash.

    Args:
        password: Plaintext password supplied for authentication.
        password_hash: Previously stored Argon2id hash.

    Returns:
        True when the password matches the hash.
    """
    return PASSWORD_HASHER.verify(password, password_hash)


def create_session(db: OrmSession, user: User) -> tuple[str, str, Session]:
    """Create and persist an opaque session and its CSRF token.

    Args:
        db: Active SQLAlchemy session.
        user: Authenticated user who owns the new session.

    Returns:
        Raw session token, raw CSRF token, and the persisted session record.
    """
    raw_session = secrets.token_urlsafe(SESSION_TOKEN_ENTROPY_BYTES)
    raw_csrf = secrets.token_urlsafe(SESSION_TOKEN_ENTROPY_BYTES)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    session = Session(
        user_id=user.id,
        session_token_hash=_digest(raw_session),
        csrf_token_hash=_digest(raw_csrf),
        created_at=now,
        expires_at=now + timedelta(seconds=settings.session_ttl_seconds),
    )
    db.add(session)
    db.commit()
    return raw_session, raw_csrf, session


def get_auth_context(
    request: Request,
    db: OrmSession = Depends(get_db),
) -> AuthContext:
    """Resolve the current user's unexpired session from the request cookie.

    Args:
        request: Incoming request containing the session cookie.
        db: Database session used to look up the stored session and user.

    Returns:
        Authenticated user and session context.

    Raises:
        HTTPException: If the cookie is missing, expired, or invalid.
    """
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    session = db.scalar(
        select(Session).where(
            Session.session_token_hash == _digest(token),
            Session.expires_at > now,
        )
    )
    if session is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    user = db.get(User, session.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return AuthContext(user=user, session=session)


def require_csrf(
    context: AuthContext = Depends(get_auth_context),
    csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> AuthContext:
    """Validate the CSRF header for a state-changing request.

    Args:
        context: Authenticated session context.
        csrf_token: Token supplied in the ``X-CSRF-Token`` header.

    Returns:
        The authenticated context when its CSRF token matches.

    Raises:
        HTTPException: If the CSRF token is missing or invalid.
    """
    if not csrf_token or not compare_digest(
        context.session.csrf_token_hash, _digest(csrf_token)
    ):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token")
    return context


def set_session_cookie(response: Response, raw_token: str) -> None:
    """Attach the configured HttpOnly session cookie to a response.

    Args:
        response: FastAPI response receiving the cookie.
        raw_token: Newly issued session token.
    """
    response.set_cookie(
        SESSION_COOKIE_NAME,
        raw_token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    """Expire the session cookie in the browser.

    Args:
        response: FastAPI response receiving the deletion cookie.
    """
    response.delete_cookie(
        SESSION_COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
