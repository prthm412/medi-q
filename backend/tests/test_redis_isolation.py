from app.core.config import settings
from app.core.redis_client import redis_client


def test_tests_use_dedicated_redis_db():
    assert settings.REDIS_URL.endswith("/15")
    assert redis_client.connection_pool.connection_kwargs.get("db") == 15


def test_each_test_starts_with_empty_redis():
    assert redis_client.dbsize() == 0
    redis_client.set("leak-check", "1")


def test_keys_from_previous_test_are_gone():
    # Relies on file order: runs right after the test that set the key.
    assert redis_client.get("leak-check") is None