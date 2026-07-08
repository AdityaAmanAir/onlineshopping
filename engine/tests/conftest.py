"""
Shared test fixtures for the recommendation engine test suite.
Uses an in-memory SQLite database to ensure test isolation.

The lifespan is bypassed to prevent the seeder and model trainer
from running during unit tests.
"""

import pytest
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.models.tables import Base

# In-memory SQLite for test isolation
TEST_DB_URL = "sqlite:///:memory:"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


def _create_test_app() -> FastAPI:
    """
    Build a FastAPI app identical to production but with a no-op lifespan.
    This avoids importing app.main which triggers the trainer singleton
    and the seeder on startup.
    """

    @asynccontextmanager
    async def _test_lifespan(app: FastAPI):
        # No seeding, no model training during tests
        Base.metadata.create_all(bind=test_engine)
        yield

    from app.auth.router import router as auth_router
    from app.events.router import router as events_router
    from app.recommendations.router import router as recommendations_router
    from app.ab_testing.router import router as ab_router
    from app.products.router import router as products_router

    test_app = FastAPI(lifespan=_test_lifespan)

    API_PREFIX = "/api/v1"
    test_app.include_router(auth_router, prefix=API_PREFIX)
    test_app.include_router(events_router, prefix=API_PREFIX)
    test_app.include_router(recommendations_router, prefix=API_PREFIX)
    test_app.include_router(ab_router, prefix=API_PREFIX)
    test_app.include_router(products_router, prefix=API_PREFIX)

    return test_app


@pytest.fixture(scope="function")
def db_session():
    """Create fresh tables for each test, yield a session, then tear down."""
    Base.metadata.create_all(bind=test_engine)
    session = TestSession()
    yield session
    session.close()
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session):
    """FastAPI test client with overridden DB dependency and no-op lifespan."""
    test_app = _create_test_app()
    test_app.dependency_overrides[get_db] = override_get_db
    Base.metadata.create_all(bind=test_engine)
    with TestClient(test_app) as c:
        yield c
    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
