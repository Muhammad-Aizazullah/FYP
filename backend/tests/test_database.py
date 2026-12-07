from sqlalchemy.orm import DeclarativeBase

from app.db.base import Base
from app.db.session import SessionLocal, engine


def test_base_is_declarative_base():
    assert issubclass(Base, DeclarativeBase)


def test_database_engine_is_configured():
    assert engine is not None
    assert engine.dialect.name == "postgresql"


def test_session_factory_is_configured():
    assert SessionLocal.kw["autoflush"] is False
    assert SessionLocal.kw["autocommit"] is False
