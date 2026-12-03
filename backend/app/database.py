from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.config import PROJECT_ROOT, settings
from app.models import Base

database_path = settings.database_path
if not database_path.is_absolute():
    database_path = PROJECT_ROOT / database_path
database_path = database_path.resolve()
database_path.parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(
    f"sqlite:///{database_path.as_posix()}",
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine, "connect")
def enable_sqlite_foreign_keys(connection, _record) -> None:
    """Enable SQLite foreign-key enforcement for each new connection.

    Args:
        connection: Newly opened DB-API connection.
        _record: SQLAlchemy connection record associated with the connection.
    """
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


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
