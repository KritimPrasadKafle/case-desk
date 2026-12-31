from app.core.config import get_settings
from app.core.storage import get_storage

PDF = b"%PDF-1.4\n%fake but well-formed enough for an upload test\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


async def test_case_starts_at_intake_assigned_to_its_creator(org_a):
    case = await org_a.add_case()
    assert case["stage"] == "intake"
    assert case["destination"] == "AU"
    assert case["assigned_to"] == org_a.admin["id"]


async def test_cases_can_be_filtered_by_stage(org_a):
    case = await org_a.add_case()
    await org_a.client.patch(
        f"/cases/{case['id']}/stage", headers=org_a.headers, json={"stage": "documents"}
    )
    in_documents = await org_a.client.get("/cases?stage=documents", headers=org_a.headers)
    in_intake = await org_a.client.get("/cases?stage=intake", headers=org_a.headers)
    assert case["id"] in [c["id"] for c in in_documents.json()]
    assert case["id"] not in [c["id"] for c in in_intake.json()]


async def test_counsellor_cannot_approve_or_return_a_case(org_a):
    case = await org_a.add_case()
    counsellor = await org_a.add_user("counsellor")
    for stage in ("approved", "returned"):
        r = await org_a.client.patch(
            f"/cases/{case['id']}/stage", headers=counsellor, json={"stage": stage}
        )
        assert r.status_code == 403, stage
    still = await org_a.client.get(f"/cases/{case['id']}", headers=org_a.headers)
    assert still.json()["stage"] == "intake"


async def test_reviewer_can_approve_a_case(org_a):
    case = await org_a.add_case()
    reviewer = await org_a.add_user("reviewer")
    r = await org_a.client.patch(
        f"/cases/{case['id']}/stage",
        headers=reviewer,
        json={"stage": "approved", "comment": "Complete"},
    )
    assert r.status_code == 200
    assert r.json()["stage"] == "approved"


async def test_upload_stores_the_file_and_records_it(org_a):
    case = await org_a.add_case()

    r = await org_a.client.post(
        f"/cases/{case['id']}/documents",
        headers=org_a.headers,
        files={"file": ("bank statement (final).pdf", PDF, "application/pdf")},
    )
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["status"] == "uploaded"
    assert doc["size_bytes"] == len(PDF)
    assert doc["filename"] == "bank_statement_final_.pdf"

    listed = await org_a.client.get(f"/cases/{case['id']}/documents", headers=org_a.headers)
    assert [d["id"] for d in listed.json()] == [doc["id"]]

    key = f"{org_a.id}/{case['id']}/{doc['id']}/{doc['filename']}"
    assert await get_storage().load(key) == PDF


async def test_upload_rejects_unsupported_type(org_a):
    case = await org_a.add_case()
    r = await org_a.client.post(
        f"/cases/{case['id']}/documents",
        headers=org_a.headers,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert r.status_code == 415


async def test_upload_rejects_content_that_does_not_match_its_declared_type(org_a):
    case = await org_a.add_case()
    r = await org_a.client.post(
        f"/cases/{case['id']}/documents",
        headers=org_a.headers,
        files={"file": ("photo.png", PDF, "image/png")},
    )
    assert r.status_code == 415


async def test_upload_rejects_empty_and_oversized_files(org_a, monkeypatch):
    case = await org_a.add_case()
    url = f"/cases/{case['id']}/documents"

    empty = await org_a.client.post(
        url, headers=org_a.headers, files={"file": ("a.pdf", b"", "application/pdf")}
    )
    assert empty.status_code == 422

    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    too_big = PNG + b"\x00" * (1024 * 1024)
    big = await org_a.client.post(
        url, headers=org_a.headers, files={"file": ("a.png", too_big, "image/png")}
    )
    assert big.status_code == 413


async def test_one_firm_cannot_upload_to_or_list_another_firms_case(org_a, org_b):
    case = await org_a.add_case()
    url = f"/cases/{case['id']}/documents"
    upload = await org_b.client.post(
        url, headers=org_b.headers, files={"file": ("a.pdf", PDF, "application/pdf")}
    )
    assert upload.status_code == 404
    assert (await org_b.client.get(url, headers=org_b.headers)).status_code == 404
