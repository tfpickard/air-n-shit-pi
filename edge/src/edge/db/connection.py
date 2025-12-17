"""
Database connection management
"""

import os
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .models import Base

# Global session factory (initialized by init_db)
SessionLocal: sessionmaker[Session] | None = None


def get_database_url(db_path: str | None = None) -> str:
    """
    Get database URL from environment or path

    Args:
        db_path: Path to SQLite database file

    Returns:
        SQLAlchemy database URL
    """
    # Check environment variable first
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        return db_url

    # Use provided path or default
    if db_path is None:
        db_path = os.getenv("DATABASE_PATH", "/var/lib/edge-sensors/data.db")

    return f"sqlite:///{db_path}"


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_conn: object, connection_record: object) -> None:
    """
    Set SQLite pragmas on connection

    Enables WAL mode and other optimizations
    """
    cursor = dbapi_conn.cursor()  # type: ignore
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


def init_db(db_path: str | None = None, echo: bool = False) -> Engine:
    """
    Initialize database connection and session factory

    Args:
        db_path: Path to SQLite database file
        echo: Enable SQL query logging

    Returns:
        SQLAlchemy engine
    """
    global SessionLocal

    db_url = get_database_url(db_path)

    # Create engine with connection pooling
    # For SQLite, use StaticPool for thread safety
    if db_url.startswith("sqlite"):
        engine = create_engine(
            db_url,
            echo=echo,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    else:
        engine = create_engine(
            db_url,
            echo=echo,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )

    # Create session factory
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    return engine


def create_tables(engine: Engine) -> None:
    """
    Create all database tables

    Args:
        engine: SQLAlchemy engine
    """
    Base.metadata.create_all(bind=engine)


def get_session_local() -> sessionmaker[Session]:
    """
    Get session factory

    Returns:
        Session factory

    Raises:
        RuntimeError: If database not initialized
    """
    if SessionLocal is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return SessionLocal


@contextmanager
def get_db() -> Generator[Session, None, None]:
    """
    Get database session context manager

    Usage:
        with get_db() as db:
            # Use db session
            results = db.query(Reading).all()

    Yields:
        Database session

    Raises:
        RuntimeError: If database not initialized
    """
    if SessionLocal is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")

    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_db_dependency() -> Generator[Session, None, None]:
    """
    FastAPI dependency for database session

    Usage:
        @app.get("/readings")
        def get_readings(db: Session = Depends(get_db_dependency)):
            return db.query(Reading).all()

    Yields:
        Database session
    """
    with get_db() as db:
        yield db
