"""Database engine, session factory and an exact-decimal column type.

Money and quantities are never stored as binary floats. On PostgreSQL the
``Dec`` type maps to NUMERIC; on SQLite (which has no exact decimal storage)
it is stored as TEXT and converted back to ``decimal.Decimal`` on read.
"""
from __future__ import annotations

import os
from decimal import Decimal

from sqlalchemy import Numeric, String, create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.types import TypeDecorator

DEFAULT_DB = "sqlite:///" + os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "factoryflow.db")


def get_database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DB)


class Dec(TypeDecorator):
    """Exact decimal column: NUMERIC(18, 4) on PostgreSQL, TEXT on SQLite."""

    impl = String
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "sqlite":
            return dialect.type_descriptor(String(40))
        return dialect.type_descriptor(Numeric(18, 4))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        value = Decimal(str(value))
        return str(value) if dialect.name == "sqlite" else value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return Decimal(str(value))


class Base(DeclarativeBase):
    pass


def make_engine(url: str | None = None):
    url = url or get_database_url()
    kwargs = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        path = url.replace("sqlite:///", "")
        if path and path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    engine = create_engine(url, future=True, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _):  # enforce foreign keys on SQLite
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    return engine


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def rebind(url: str):
    """Point the global engine/session at another database (tests, demo reset)."""
    global engine
    engine.dispose()
    engine = make_engine(url)
    SessionLocal.configure(bind=engine)
    return engine


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
