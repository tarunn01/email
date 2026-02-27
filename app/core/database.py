"""
Database Configuration and Session Management

This module sets up SQLAlchemy for database operations.

KEY CONCEPTS:
- Engine: The connection pool to your database
- SessionLocal: Factory for creating database sessions
- Base: Parent class for all your ORM models
- get_db: Dependency injection for FastAPI routes
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from app.core.config import settings

# Create the SQLAlchemy engine
# pool_pre_ping=True: Tests connections before using them (handles stale connections)
# echo=True in development to see SQL queries (NEVER in production - security risk)
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    echo=settings.DEBUG,  # Only log SQL in debug mode
)

# SessionLocal: Factory for creating new database sessions
# autocommit=False: You must explicitly commit transactions
# autoflush=False: Don't auto-sync objects to DB (more control)
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# Base class for all SQLAlchemy models
# All your models will inherit from this
Base = declarative_base()


def get_db():
    """
    Dependency that provides a database session.

    Usage in FastAPI routes:
        @app.get("/items")
        def get_items(db: Session = Depends(get_db)):
            return db.query(Item).all()

    The session is automatically closed when the request completes,
    even if an exception occurs (thanks to try/finally).
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
