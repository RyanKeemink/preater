from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import PROJECT_ROOT, settings
from app.models import Base


def _normalize_database_url(database_url: str) -> URL:
    """Select psycopg 3 for standard PostgreSQL URLs such as Neon connection strings."""
    url = make_url(database_url)
    if url.drivername in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql+psycopg")
    return url


if settings.database_url:
    engine = create_engine(
        _normalize_database_url(settings.database_url),
        pool_pre_ping=True,
        pool_size=1,
        max_overflow=0,
        pool_recycle=300,
    )
else:
    database_path = settings.database_path
    if not database_path.is_absolute():
        database_path = PROJECT_ROOT / database_path
    database_path = database_path.resolve()
    database_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )


def enable_sqlite_foreign_keys(connection, _record) -> None:
    """Enable SQLite foreign-key enforcement for each new connection.

    Args:
        connection: Newly opened DB-API connection.
        _record: SQLAlchemy connection record associated with the connection.
    """
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


if engine.dialect.name == "sqlite":
    event.listen(engine, "connect", enable_sqlite_foreign_keys)


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield a request-scoped database session and always close it.

    Yields:
        Active SQLAlchemy session for the current request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def initialize_database() -> None:
    """Create application tables and seed the standard profile transactionally."""
    from app.seed_profiles import seed_standard_profile

    Base.metadata.create_all(engine)
    with SessionLocal.begin() as db:
        seed_standard_profile(db)
