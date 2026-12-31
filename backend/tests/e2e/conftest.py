"""End-to-end tests talk to a running stack over real HTTP. Nothing is faked:
the API, PostgreSQL, the outbox relay, RabbitMQ and the worker all take part.

They are skipped unless E2E_BASE_URL is set:

    make up
    make test-e2e        # sets E2E_BASE_URL=http://localhost:8000

The stack must have registration open (ALLOW_REGISTRATION=true, the default).
"""

import os

import httpx
import pytest

BASE_URL = os.environ.get("E2E_BASE_URL", "").rstrip("/")


def pytest_collection_modifyitems(items):
    if BASE_URL:
        return
    skip = pytest.mark.skip(reason="E2E_BASE_URL is not set; start the stack and run make test-e2e")
    for item in items:
        if "/e2e/" in item.nodeid.replace("\\", "/"):
            item.add_marker(skip)


@pytest.fixture
def api():
    with httpx.Client(base_url=f"{BASE_URL}/api/v1", timeout=10) as client:
        yield client


@pytest.fixture
def root():
    with httpx.Client(base_url=BASE_URL, timeout=10) as client:
        yield client
