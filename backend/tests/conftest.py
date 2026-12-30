from collections.abc import Generator

import pytest

from app.core.rate_limit import reset_rate_limiters


@pytest.fixture(autouse=True)
def _reset_rate_limit_state() -> Generator[None, None, None]:
    """Ensure in-memory rate-limit counters never bleed across tests."""
    reset_rate_limiters()
    yield
    reset_rate_limiters()
