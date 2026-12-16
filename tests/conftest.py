import pytest


@pytest.fixture(autouse=True)
def fresh_settings():
    """Settings are cached; tests change the environment."""
    from config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
