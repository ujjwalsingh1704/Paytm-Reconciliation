from collections.abc import Generator
import os
from pathlib import Path
from typing import TypeVar

from fastapi import HTTPException
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Query, Session, sessionmaker

from app.settings import settings

API_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = API_ROOT.parent
STORAGE = Path(os.getenv("STORAGE_DIR", str(API_ROOT / "storage"))).resolve()
STORAGE.mkdir(parents=True, exist_ok=True)

ModelT = TypeVar("ModelT")


def _database_url() -> str:
    url = settings.database_url
    if url.startswith("sqlite:///./"):
        path = (PROJECT_ROOT / url.removeprefix("sqlite:///./")).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        return "sqlite:///" + path.as_posix()
    return url


DATABASE_URL = _database_url()
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)


@event.listens_for(engine, "connect")
def _sqlite_pragmas(dbapi_connection, _connection_record):
    if DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)


@event.listens_for(Session, "after_begin")
def apply_tenant_rls_context(session, _transaction, connection):
    org_id = session.info.get("tenant_org_id")
    if org_id and connection.dialect.name == "postgresql":
        connection.execute(text("SELECT set_config('app.current_org_id', :org_id, true)"), {"org_id": org_id})


def set_tenant_context(db: Session, org_id: str) -> None:
    """Attach tenant scope to this transaction and all later transactions in the session."""
    db.info["tenant_org_id"] = org_id
    connection = db.connection()
    if connection.dialect.name == "postgresql":
        connection.execute(text("SELECT set_config('app.current_org_id', :org_id, true)"), {"org_id": org_id})


def scoped_query(db: Session, model: type[ModelT], org_id: str) -> Query[ModelT]:
    """Return a SQLAlchemy query always constrained to the active tenant org_id."""
    if not org_id:
        raise ValueError("Tenant org_id is required for scoped queries.")
    org_col = getattr(model, "org_id", None)
    if org_col is None:
        raise TypeError(f"{model.__name__} is not a tenant-scoped model.")
    return db.query(model).filter(org_col == org_id)


def get_owned_or_404(
    db: Session,
    model: type[ModelT],
    record_id: str,
    org_id: str,
    detail: str = "Record not found in this workspace.",
) -> ModelT:
    """Fetch a tenant-owned row by primary key and org_id or raise 404."""
    id_col = getattr(model, "id", None)
    if id_col is None:
        raise TypeError(f"{model.__name__} has no id column.")
    row = scoped_query(db, model, org_id).filter(id_col == record_id).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail=detail)
    return row


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
