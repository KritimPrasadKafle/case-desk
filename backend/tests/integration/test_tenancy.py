"""Tenant isolation, tested twice: through the API, and directly against the
database with no application filter at all. The second kind is the one that
proves row-level security is doing the work."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db import SessionLocal, assert_role_respects_rls, enable_auth_lookup, set_tenant

# --- through the API ---------------------------------------------------------


async def test_one_firm_cannot_list_or_read_another_firms_students(org_a, org_b):
    student = await org_a.add_student("Private Student")

    listed = await org_b.client.get("/students", headers=org_b.headers)
    assert listed.status_code == 200
    assert student["id"] not in [s["id"] for s in listed.json()]

    direct = await org_b.client.get(f"/students/{student['id']}", headers=org_b.headers)
    assert direct.status_code == 404


async def test_one_firm_cannot_open_a_case_on_another_firms_student(org_a, org_b):
    student = await org_a.add_student()
    r = await org_b.client.post("/cases", headers=org_b.headers, json={"student_id": student["id"]})
    assert r.status_code == 404


async def test_one_firm_cannot_read_or_move_another_firms_case(org_a, org_b):
    case = await org_a.add_case()
    assert (
        await org_b.client.get(f"/cases/{case['id']}", headers=org_b.headers)
    ).status_code == 404
    moved = await org_b.client.patch(
        f"/cases/{case['id']}/stage", headers=org_b.headers, json={"stage": "documents"}
    )
    assert moved.status_code == 404


async def test_users_list_is_limited_to_own_firm(org_a, org_b):
    listed = await org_a.client.get("/users", headers=org_a.headers)
    emails = [u["email"] for u in listed.json()]
    assert org_a.admin["email"] in emails
    assert org_b.admin["email"] not in emails


# --- directly against the database -------------------------------------------


async def test_rls_hides_other_tenants_rows_even_without_a_where_clause(org_a, org_b):
    a_student = await org_a.add_student("A's student")
    b_student = await org_b.add_student("B's student")

    async with SessionLocal() as session:
        await set_tenant(session, org_a.id)
        ids = {str(r[0]) for r in await session.execute(text("select id from students"))}
    assert a_student["id"] in ids
    assert b_student["id"] not in ids


async def test_rls_shows_nothing_when_no_tenant_is_set(org_a):
    await org_a.add_student()
    async with SessionLocal() as session:
        for table in ("organisations", "users", "students", "cases", "documents", "audit_events"):
            count = (await session.execute(text(f"select count(*) from {table}"))).scalar_one()  # noqa: S608
            assert count == 0, f"{table} leaked rows with no tenant set"


async def test_rls_rejects_writing_a_row_for_another_tenant(org_a, org_b):
    async with SessionLocal() as session:
        await set_tenant(session, org_a.id)
        with pytest.raises(DBAPIError, match="row-level security"):
            await session.execute(
                text(
                    "insert into students (id, organisation_id, full_name, consent_given) "
                    "values (:id, :org, 'Planted', false)"
                ),
                {"id": uuid.uuid4(), "org": uuid.UUID(org_b.id)},
            )


async def test_rls_blocks_updating_another_tenants_row(org_a, org_b):
    b_student = await org_b.add_student("Untouched")
    async with SessionLocal() as session:
        await set_tenant(session, org_a.id)
        result = await session.execute(
            text("update students set full_name = 'Changed' where id = :id"),
            {"id": uuid.UUID(b_student["id"])},
        )
        await session.commit()
    assert result.rowcount == 0
    check = await org_b.client.get(f"/students/{b_student['id']}", headers=org_b.headers)
    assert check.json()["full_name"] == "Untouched"


async def test_auth_lookup_can_read_users_but_not_change_them(org_a):
    async with SessionLocal() as session:
        await enable_auth_lookup(session)
        seen = (
            await session.execute(
                text("select count(*) from users where email = :e"), {"e": org_a.admin["email"]}
            )
        ).scalar_one()
        assert seen == 1
        changed = await session.execute(
            text("update users set role = 'admin' where email = :e"), {"e": org_a.admin["email"]}
        )
        assert changed.rowcount == 0
        # The lookup switch opens users only, nothing else.
        assert (await session.execute(text("select count(*) from students"))).scalar_one() == 0


async def test_application_role_does_not_bypass_rls():
    await assert_role_respects_rls()
