from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as OrmSession

from app.auth import (
    AuthContext,
    allow_auth_attempt,
    clear_session_cookie,
    create_session,
    get_auth_context,
    hash_password,
    require_csrf,
    reset_auth_attempts,
    set_session_cookie,
    verify_password,
)
from app.database import get_db
from app.models import User
from app.schemas import Credentials

router = APIRouter(prefix="/api")


@router.post("/register", status_code=201)
def register(
    payload: Credentials,
    request: Request,
    response: Response,
    db: OrmSession = Depends(get_db),
):
    """Create an advisor account and immediately establish a session.

    Args:
        payload: Validated email and password.
        request: Incoming request used for authentication throttling.
        response: Response receiving the HttpOnly session cookie.
        db: Database session used to persist the account and session.

    Returns:
        Account email and the session's CSRF token.
    """
    if not allow_auth_attempt(request, "register"):
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")
    email = str(payload.email).strip().lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    user = User(email=email, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.flush()
        raw_session, csrf_token, _session = create_session(db, user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="An account with this email already exists"
        ) from exc
    reset_auth_attempts(request, "register")
    set_session_cookie(response, raw_session)
    return {"email": user.email, "csrfToken": csrf_token}


@router.post("/login")
def login(
    payload: Credentials,
    request: Request,
    response: Response,
    db: OrmSession = Depends(get_db),
):
    """Authenticate an advisor and issue a new cookie session.

    Args:
        payload: Validated email and password.
        request: Incoming request used for authentication throttling.
        response: Response receiving the HttpOnly session cookie.
        db: Database session used to look up the account and persist its session.

    Returns:
        Account email and the session's CSRF token.
    """
    if not allow_auth_attempt(request, "login"):
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")

    email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    password_hash = user.password_hash
    valid_password = verify_password(payload.password, password_hash)
    if not valid_password:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    raw_session, csrf_token, _session = create_session(db, user)
    reset_auth_attempts(request, "login")
    set_session_cookie(response, raw_session)
    return {"email": user.email, "csrfToken": csrf_token}


@router.post("/logout", status_code=204)
def logout(
    response: Response,
    context: AuthContext = Depends(require_csrf),
    db: OrmSession = Depends(get_db),
):
    """Revoke the current session and expire its browser cookie.

    Args:
        response: Response receiving the cookie deletion.
        context: Authenticated session validated with the CSRF token.
        db: Database session used to remove the server-side session.

    Returns:
        Empty HTTP 204 response.
    """
    db.delete(context.session)
    db.commit()
    clear_session_cookie(response)
    response.status_code = 204
    return response


@router.get("/me")
def me(context: AuthContext = Depends(get_auth_context)):
    """Return the email associated with the caller's active session.

    Args:
        context: Authenticated advisor session.

    Returns:
        The signed-in advisor's email address.
    """
    return {"email": context.user.email}
