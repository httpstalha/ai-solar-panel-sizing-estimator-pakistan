import pytest

from solar_sizing_estimator.config import Settings


@pytest.fixture
def settings() -> Settings:
    return Settings()
