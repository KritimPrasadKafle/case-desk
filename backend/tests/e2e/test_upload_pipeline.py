"""One journey through the whole running system."""

import time
import uuid

PDF = b"%PDF-1.4\nend-to-end test, not a real document\n"
WAIT_SECONDS = 30


def test_the_stack_is_up(root):
    assert root.get("/health").json() == {"status": "ok"}


def test_an_uploaded_document_reaches_the_worker(api):
    registered = api.post(
        "/auth/register",
        json={
            "organisation_name": "E2E Consultancy",
            "full_name": "E2E Admin",
            "email": f"e2e-{uuid.uuid4().hex[:12]}@example.com",
            "password": "e2e-correct-horse-battery",
        },
    )
    assert registered.status_code == 201, registered.text
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}

    student = api.post(
        "/students", headers=headers, json={"full_name": "E2E Student", "consent_given": True}
    )
    assert student.status_code == 201, student.text

    case = api.post("/cases", headers=headers, json={"student_id": student.json()["id"]})
    assert case.status_code == 201, case.text
    documents_url = f"/cases/{case.json()['id']}/documents"

    uploaded = api.post(
        documents_url, headers=headers, files={"file": ("passport.pdf", PDF, "application/pdf")}
    )
    assert uploaded.status_code == 201, uploaded.text
    assert uploaded.json()["status"] == "uploaded"

    # The relay publishes the outbox row and the worker picks the message up.
    # Both happen after the response, so wait for the status to change.
    deadline = time.monotonic() + WAIT_SECONDS
    status = "uploaded"
    while time.monotonic() < deadline and status == "uploaded":
        time.sleep(0.5)
        status = api.get(documents_url, headers=headers).json()[0]["status"]

    assert status == "processing", (
        f"The worker did not pick the document up within {WAIT_SECONDS}s. "
        "Check: docker compose logs relay worker"
    )
