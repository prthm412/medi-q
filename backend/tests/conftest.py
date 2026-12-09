import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import os
from urllib.parse import urlsplit

TEST_REDIS_DB = 15

# Point the whole test process at a dedicated Redis database. Must run before
# anything imports app.*, because config.py reads REDIS_URL at import time.
_redis_url = os.environ.get("REDIS_URL", "redis://redis:6379/0")
os.environ["REDIS_URL"] = urlsplit(_redis_url)._replace(path=f"/{TEST_REDIS_DB}").geturl()

from app.db.session import SessionLocal, engine, get_db
from app.main import app
from app.core.redis_client import redis_client


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

@pytest.fixture(autouse=True)
def isolated_redis():
    # Refuse to flush anything except the dedicated test database.
    assert redis_client.connection_pool.connection_kwargs.get("db") == TEST_REDIS_DB
    redis_client.flushdb()
    yield
    redis_client.flushdb()