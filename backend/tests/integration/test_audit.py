import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db import SessionLocal, set_tenant

PDF = b"%PDF-1.4\naudit test\n"


async def test_case_trail_records_each_step_in_order_with_its_actor(org_a):
    reviewer = await org_a.add_user("reviewer")
    case = await org_a.add_case()
    await org_a.client.post(
        f"/cases/{case['id']}/documents",
        headers=org_a.headers,
        files={"file": ("a.pdf", PDF, "application/pdf")},
    )
    await org_a.client.patch(
        f"/cases/{case['id']}/stage",
        headers=reviewer,
        json={"stage": "returned", "comment": "Sponsor letter missing"},
    )

    trail = await org_a.client.get(f"/cases/{case['id']}/audit", headers=org_a.headers)
    assert trail.status_code == 200
    events = trail.json()
    assert [e["action"] for e in events] == [
        "case.created",
        "document.uploaded",
        "case.stage_changed",
    ]
    assert events[0]["actor_id"] == org_a.admin["id"]
    change = events[2]
    assert change["actor_id"] != org_a.admin["id"]  # the reviewer, not the admin
    assert change["data"] == {
        "from": "intake",
        "to": "returned",
        "comment": "Sponsor letter missing",
    }


async def test_a_refused_action_leaves_no_audit_event(org_a):
    case = await org_a.add_case()
    counsellor = await org_a.add_user("counsellor")
    await org_a.client.patch(
        f"/cases/{case['id']}/stage", headers=counsellor, json={"stage": "approved"}
    )
    trail = await org_a.client.get(f"/cases/{case['id']}/audit", headers=org_a.headers)
    assert [e["action"] for e in trail.json()] == ["case.created"]


async def test_one_firm_cannot_read_another_firms_trail(org_a, org_b):
    case = await org_a.add_case()
    r = await org_b.client.get(f"/cases/{case['id']}/audit", headers=org_b.headers)
    assert r.status_code == 404


@pytest.mark.parametrize(
    "statement",
    ["update audit_events set action = 'tampered'", "delete from audit_events"],
)
async def test_audit_events_cannot_be_changed_or_deleted(org_a, statement):
    await org_a.add_case()
    async with SessionLocal() as session:
        await set_tenant(session, org_a.id)
        with pytest.raises(DBAPIError, match="append-only"):
            await session.execute(text(statement))


async def test_a_user_with_audit_history_cannot_be_deleted(org_a):
    async with SessionLocal() as session:
        await set_tenant(session, org_a.id)
        with pytest.raises(DBAPIError):
            await session.execute(
                text("delete from users where id = :id"), {"id": uuid.UUID(org_a.admin["id"])}
            )
