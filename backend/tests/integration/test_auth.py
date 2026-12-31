from tests.integration.conftest import PASSWORD, ROOT_URL, unique_email


async def test_health(client):
    r = await client.get(f"{ROOT_URL}/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_register_creates_admin_who_can_read_own_profile(org_a):
    assert org_a.admin["role"] == "admin"
    assert org_a.admin["is_active"] is True


async def test_register_rejects_duplicate_email(client):
    email = unique_email()
    body = {
        "organisation_name": "First",
        "full_name": "A",
        "email": email,
        "password": PASSWORD,
    }
    assert (await client.post("/auth/register", json=body)).status_code == 201
    again = await client.post("/auth/register", json={**body, "organisation_name": "Second"})
    assert again.status_code == 409


async def test_register_rejects_short_password(client):
    r = await client.post(
        "/auth/register",
        json={
            "organisation_name": "X Co",
            "full_name": "A",
            "email": unique_email(),
            "password": "short",
        },
    )
    assert r.status_code == 422


async def test_login_succeeds_with_right_password_and_fails_otherwise(client, org_a):
    email = org_a.admin["email"]
    ok = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert ok.status_code == 200
    assert ok.json()["token_type"] == "bearer"

    wrong = await client.post("/auth/login", json={"email": email, "password": "wrong-password"})
    unknown = await client.post(
        "/auth/login", json={"email": unique_email("nobody"), "password": PASSWORD}
    )
    assert wrong.status_code == 401
    assert unknown.status_code == 401
    # Same message either way: the response must not reveal which emails exist.
    assert wrong.json() == unknown.json()


async def test_email_is_case_insensitive_at_login(client, org_a):
    r = await client.post(
        "/auth/login", json={"email": org_a.admin["email"].upper(), "password": PASSWORD}
    )
    assert r.status_code == 200


async def test_protected_route_needs_a_valid_token(client):
    assert (await client.get("/students")).status_code == 401
    bad = await client.get("/students", headers={"Authorization": "Bearer not-a-token"})
    assert bad.status_code == 401


async def test_only_admin_can_create_users(org_a):
    counsellor = await org_a.add_user("counsellor")
    r = await org_a.client.post(
        "/users",
        headers=counsellor,
        json={"full_name": "X", "email": unique_email(), "password": PASSWORD},
    )
    assert r.status_code == 403


async def test_every_response_carries_a_request_id_and_echoes_a_supplied_one(client):
    generated = await client.get(f"{ROOT_URL}/health")
    assert len(generated.headers["X-Request-ID"]) == 32

    echoed = await client.get(f"{ROOT_URL}/health", headers={"X-Request-ID": "trace-abc.123"})
    assert echoed.headers["X-Request-ID"] == "trace-abc.123"

    # Anything that is not a short plain token is replaced, not echoed into logs.
    unsafe = await client.get(f"{ROOT_URL}/health", headers={"X-Request-ID": "bad id\twith spaces"})
    assert unsafe.headers["X-Request-ID"] != "bad id\twith spaces"


async def test_routes_live_under_the_versioned_prefix_only(client, org_a):
    assert (await client.get(f"{ROOT_URL}/students", headers=org_a.headers)).status_code == 404
    assert (await client.get("/students", headers=org_a.headers)).status_code == 200


async def test_application_errors_use_one_response_shape(client, org_a):
    r = await client.get("/cases/00000000-0000-0000-0000-000000000000", headers=org_a.headers)
    assert r.status_code == 404
    assert r.json() == {"detail": "Case not found"}


async def test_metrics_endpoint_reports_request_counts(client, org_a):
    await client.get("/auth/me", headers=org_a.headers)
    r = await client.get(f"{ROOT_URL}/metrics")
    assert r.status_code == 200
    assert "http_requests_total" in r.text
    assert 'handler="/api/v1/auth/me"' in r.text
