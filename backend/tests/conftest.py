"""
Pytest configuration and fixtures for the RAGSuite Crawl subsystem tests.
"""
import pytest
import asyncio
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import tempfile
import os

from ..main import app
from ..db import get_db, Base
from ..models import CrawlTarget, CrawlJob, CrawlPage


# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database session for each test."""
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db_session):
    """Create a test client with database dependency override."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def sample_target_data():
    """Sample crawl target data for testing."""
    return {
        "name": "Test Target",
        "base_url": "https://example.com",
        "depth": 2,
        "cadence": "daily",
        "respect_robots": True,
        "use_sitemap": True,
        "headless_mode": "auto",
        "allowlist_patterns": [".*example\\.com.*"],
        "denylist_patterns": [".*admin.*"],
        "content_types": ["text/html"],
        "language_detection": True,
        "dedup_enabled": True,
        "user_agent": "Test-Crawler/1.0",
        "timeout_seconds": 30,
        "max_pages": 100
    }


@pytest.fixture
def sample_target(db_session, sample_target_data):
    """Create a sample crawl target in the database."""
    target = CrawlTarget(**sample_target_data)
    db_session.add(target)
    db_session.commit()
    db_session.refresh(target)
    return target


@pytest.fixture
def sample_job(db_session, sample_target):
    """Create a sample crawl job in the database."""
    job = CrawlJob(
        target_id=sample_target.id,
        status="pending",
        job_config={"test": "config"}
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return job


@pytest.fixture
def sample_page(db_session, sample_job):
    """Create a sample crawl page in the database."""
    page = CrawlPage(
        job_id=sample_job.id,
        url="https://example.com/page1",
        title="Test Page",
        content="This is test content",
        content_hash="test_hash_123",
        status_code=200,
        content_type="text/html"
    )
    db_session.add(page)
    db_session.commit()
    db_session.refresh(page)
    return page
