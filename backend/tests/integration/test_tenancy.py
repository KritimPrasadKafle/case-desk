async def test_student_notes_are_saved_and_returned(org_a):
    created = await org_a.client.post(
        "/students",
        headers=org_a.headers,
        json={"full_name": "Asha Gurung", "notes": "Prefers calls after 5 pm"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["notes"] == "Prefers calls after 5 pm"

    fetched = await org_a.client.get(f"/students/{created.json()['id']}", headers=org_a.headers)
    assert fetched.json()["notes"] == "Prefers calls after 5 pm"

    without = await org_a.add_student()
    assert without["notes"] is None
