"""Environment shared by every test layer.

    tests/unit/         no database, no network; pure logic. Milliseconds.
    tests/integration/  the API and the workers' logic against a real PostgreSQL.
    tests/e2e/          the running Docker stack, over real HTTP and RabbitMQ.

Fixtures that need the database live in tests/integration/conftest.py, so the
unit tests run without PostgreSQL.
"""

import os
import tempfile

import pytest

# Settings are read at import time, so the environment is fixed before any app import.
os.environ["ENV"] = "test"
os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://casedesk:casedesk@localhost:5432/casedesk_test"
)
os.environ["STORAGE_BACKEND"] = "local"
os.environ["STORAGE_DIR"] = tempfile.mkdtemp(prefix="casedesk-test-")
os.environ["QUEUE_BACKEND"] = "memory"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"
os.environ["ALLOW_REGISTRATION"] = "true"


def pytest_collection_modifyitems(items):
    """Mark every test with its layer, taken from the folder it lives in."""
    for item in items:
        for layer in ("unit", "integration", "e2e"):
            if f"/{layer}/" in item.nodeid:
                item.add_marker(getattr(pytest.mark, layer))
