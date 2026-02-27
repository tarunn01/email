"""
Pytest Fixtures and Configuration

Fixtures are reusable test components that handle setup/teardown.
They let you avoid repeating initialization code in every test.
"""

import pytest
from typing import Generator
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db
from app.core.config import settings


# Use SQLite in-memory for tests (faster, no cleanup needed)
# StaticPool keeps the connection alive for the test session
SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},  # SQLite-specific
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db() -> Generator[Session, None, None]:
    """
    Create a fresh database for each test function.
    
    This fixture:
    1. Creates all tables
    2. Yields a session for the test to use
    3. Rolls back and cleans up after
    """
    # Create tables
    Base.metadata.create_all(bind=engine)
    
    # Create session
    session = TestingSessionLocal()
    
    try:
        yield session
    finally:
        session.close()
        # Drop all tables after test
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db: Session) -> Generator[TestClient, None, None]:
    """
    Create a test client with the test database.
    
    This overrides the get_db dependency to use our test database
    instead of the real one.
    """
    def override_get_db():
        try:
            yield db
        finally:
            pass
    
    # Override the dependency
    app.dependency_overrides[get_db] = override_get_db
    
    # Create test client
    with TestClient(app) as test_client:
        yield test_client
    
    # Clean up
    app.dependency_overrides.clear()


@pytest.fixture
def api_headers() -> dict:
    """Common headers for API requests."""
    return {
        "X-API-Key": settings.API_KEY,
        "Content-Type": "application/json",
    }


@pytest.fixture
def sample_email_data() -> dict:
    """Sample data for creating an email."""
    return {
        "to_email": "test@example.com",
        "subject": "Test Email",
        "html_content": "<h1>Hello!</h1><p>This is a test.</p>",
        "text_content": "Hello! This is a test.",
    }


@pytest.fixture
def sample_template_data() -> dict:
    """Sample data for creating a template."""
    return {
        "name": "test_template",
        "subject": "Hello {{ name }}!",
        "html_content": "<h1>Hello {{ name }}!</h1><p>Welcome to {{ company }}.</p>",
        "text_content": "Hello {{ name }}! Welcome to {{ company }}.",
        "description": "Test template for unit tests",
    }
