import pytest
from app.core.config import get_settings


@pytest.fixture(autouse=True)
def test_environment(monkeypatch, request):
    monkeypatch.setenv("JWT_SECRET", "test-only-secret-" + "x" * 48)
    if request.node.get_closest_marker("integration") is None:
        monkeypatch.setenv("DATABASE_PASSWORD", "test-placeholder-not-a-real-credential")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
