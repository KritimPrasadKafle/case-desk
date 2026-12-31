"""Integration test setup. These tests run against a real PostgreSQL database,
because the thing most worth testing here, row-level security, does not exist
anywhere else.

The database role must NOT be a superuser, or the isolation tests would pass
for the wrong reason. See the README for how to create it.
"""

import asyncio
import os
import subprocess
import sys
import uuid
from pathlib import Path

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[2]
PASSWORD = "correct-horse-battery"
ROOT_URL = "http://test"
API_URL = f"{ROOT_URL}/api/v1"


async def _reset_schema() -> None:
    dsn = os.environ["DATABASE_URL"].replace("+asyncpg", "")
    conn = await asyncpg.connect(dsn)
    try:
        await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        await conn.execute("CREATE SCHEMA public")
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
def _database() -> None:
    """Start every run from an empty schema, built by the real migrations."""
    asyncio.run(_reset_schema())
    subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        check=True,
        cwd=BACKEND_DIR,
        env=os.environ.copy(),
    )


@pytest.fixture
async def client():
    # Relative URLs in tests are joined onto the versioned API prefix.
    async with AsyncClient(transport=ASGITransport(app=app), base_url=API_URL) as c:
        yield c


def unique_email(prefix: str = "user") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}@example.com"


class Org:
    """A registered consultancy with its admin's auth headers."""

    def __init__(self, client: AsyncClient, headers: dict[str, str], admin: dict) -> None:
        self.client = client
        self.headers = headers
        self.admin = admin
        self.id = admin["organisation_id"]

    async def add_user(self, role: str) -> dict[str, str]:
        """Create a user with the given role and return their auth headers."""
        email = unique_email(role)
        created = await self.client.post(
            "/users",
            headers=self.headers,
            json={"full_name": f"Test {role}", "email": email, "password": PASSWORD, "role": role},
        )
        assert created.status_code == 201, created.text
        login = await self.client.post("/auth/login", json={"email": email, "password": PASSWORD})
        assert login.status_code == 200, login.text
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    async def add_student(self, name: str = "Asha Gurung") -> dict:
        r = await self.client.post(
            "/students", headers=self.headers, json={"full_name": name, "consent_given": True}
        )
        assert r.status_code == 201, r.text
        return r.json()

    async def add_case(self, student_id: str | None = None) -> dict:
        if student_id is None:
            student_id = (await self.add_student())["id"]
        r = await self.client.post("/cases", headers=self.headers, json={"student_id": student_id})
        assert r.status_code == 201, r.text
        return r.json()


async def register_org(client: AsyncClient, name: str = "Test Consultancy") -> Org:
    r = await client.post(
        "/auth/register",
        json={
            "organisation_name": name,
            "full_name": "Admin Person",
            "email": unique_email("admin"),
            "password": PASSWORD,
        },
    )
    assert r.status_code == 201, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    me = await client.get("/auth/me", headers=headers)
    assert me.status_code == 200, me.text
    return Org(client, headers, me.json())


@pytest.fixture
async def org_a(client: AsyncClient) -> Org:
    return await register_org(client, "Consultancy A")


@pytest.fixture
async def org_b(client: AsyncClient) -> Org:
    return await register_org(client, "Consultancy B")
