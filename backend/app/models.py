from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.constants import (
    EMAIL_MAX_LENGTH,
    MAX_ADDRESS_LENGTH,
    MAX_CLIENT_NAME_LENGTH,
    PASSWORD_HASH_MAX_LENGTH,
    PROFILE_CATEGORY_CODE_MAX_LENGTH,
    PROFILE_CODE_MAX_LENGTH,
    PROFILE_DIRECTION_CODES_MAX_LENGTH,
    PROFILE_SOURCE_FILENAME_MAX_LENGTH,
    PROFILE_SOURCE_URL_MAX_LENGTH,
    PROFILE_TIMESTAMP_STORAGE_LENGTH,
    PROFILE_TYPE_MAX_LENGTH,
    PROFILE_VERSION_MAX_LENGTH,
    TOKEN_DIGEST_HEX_LENGTH,
)


class Base(DeclarativeBase):
    """Declarative base for the application's SQLAlchemy models."""

    pass


class User(Base):
    """Advisor account with a normalized email and password hash."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(EMAIL_MAX_LENGTH), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(PASSWORD_HASH_MAX_LENGTH))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Session(Base):
    """Server-side session containing keyed token digests and expiry."""

    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    session_token_hash: Mapped[str] = mapped_column(
        String(TOKEN_DIGEST_HEX_LENGTH), unique=True, index=True
    )
    csrf_token_hash: Mapped[str] = mapped_column(String(TOKEN_DIGEST_HEX_LENGTH))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class Site(Base):
    """Solar installation data owned by a single advisor."""

    __tablename__ = "sites"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    client_name: Mapped[str] = mapped_column(String(MAX_CLIENT_NAME_LENGTH))
    address: Mapped[str] = mapped_column(String(MAX_ADDRESS_LENGTH))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    roof_area_m2: Mapped[float | None] = mapped_column(Float, nullable=True)
    peak_kwp: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class StandardProfile(Base):
    """Source metadata and normalization totals for a usage profile."""

    __tablename__ = "standard_profiles"
    __table_args__ = (
        UniqueConstraint("profile_code", "profile_version", name="uq_profile_code_version"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_code: Mapped[str] = mapped_column(String(PROFILE_CODE_MAX_LENGTH))
    profile_version: Mapped[str] = mapped_column(String(PROFILE_VERSION_MAX_LENGTH))
    category_code: Mapped[str] = mapped_column(String(PROFILE_CATEGORY_CODE_MAX_LENGTH))
    profile_type: Mapped[str] = mapped_column(String(PROFILE_TYPE_MAX_LENGTH))
    direction_codes: Mapped[str] = mapped_column(String(PROFILE_DIRECTION_CODES_MAX_LENGTH))
    application_year: Mapped[int] = mapped_column(Integer)
    data_calendar_year: Mapped[int] = mapped_column(Integer)
    source_url: Mapped[str] = mapped_column(String(PROFILE_SOURCE_URL_MAX_LENGTH))
    source_filename: Mapped[str] = mapped_column(String(PROFILE_SOURCE_FILENAME_MAX_LENGTH))
    source_hash: Mapped[str] = mapped_column(String(TOKEN_DIGEST_HEX_LENGTH))
    afname_sum: Mapped[float] = mapped_column(Float)
    invoeding_sum: Mapped[float] = mapped_column(Float)
    imported_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class StandardProfileInterval(Base):
    """Ordered quarter-hour consumption and feed-in factors for a profile."""

    __tablename__ = "standard_profile_intervals"

    profile_id: Mapped[int] = mapped_column(
        ForeignKey("standard_profiles.id", ondelete="CASCADE"), primary_key=True
    )
    interval_index: Mapped[int] = mapped_column(Integer, primary_key=True)
    cet_timestamp: Mapped[str] = mapped_column(String(PROFILE_TIMESTAMP_STORAGE_LENGTH))
    cest_start: Mapped[str] = mapped_column(String(PROFILE_TIMESTAMP_STORAGE_LENGTH))
    cest_end: Mapped[str] = mapped_column(String(PROFILE_TIMESTAMP_STORAGE_LENGTH))
    afname_factor: Mapped[float] = mapped_column(Float)
    invoeding_factor: Mapped[float] = mapped_column(Float)
