from tests.test_auth import register

SITE = {
    "clientName": "Test Client",
    "address": "1 Solar Street, The Hague",
    "latitude": 52.08,
    "longitude": 4.31,
    "roofAreaM2": 120,
    "peakKwp": 8.5,
}


def login(client, email):
    response = register(client, email=email)
    return response.json()["csrfToken"]


def test_site_crud_and_owner_isolation(client):
    csrf = login(client, "first@example.com")
    created = client.post("/api/sites", json=SITE, headers={"X-CSRF-Token": csrf})
    assert created.status_code == 201
    site = created.json()
    site_id = site["id"]
    assert site["clientName"] == "Test Client"
    assert site["peakKwp"] == 8.5

    assert client.get("/api/sites").json() == [site]
    detail = client.get(f"/api/sites/{site_id}")
    assert detail.status_code == 200

    updated_fields = {**SITE, "clientName": "Updated Client"}
    updated = client.put(
        f"/api/sites/{site_id}",
        json=updated_fields,
        headers={"X-CSRF-Token": csrf},
    )
    assert updated.status_code == 200
    assert updated.json()["clientName"] == "Updated Client"

    client.post("/api/logout", headers={"X-CSRF-Token": csrf})
    second_csrf = login(client, "second@example.com")
    assert client.get("/api/sites").json() == []
    assert client.get(f"/api/sites/{site_id}").status_code == 404
    assert client.put(
        f"/api/sites/{site_id}",
        json=SITE,
        headers={"X-CSRF-Token": second_csrf},
    ).status_code == 404
    assert client.delete(
        f"/api/sites/{site_id}",
        headers={"X-CSRF-Token": second_csrf},
    ).status_code == 404
    assert client.get(f"/api/sites/{site_id}/production").status_code == 404
    assert (
        client.get(
            f"/api/sites/{site_id}/battery?capacityKwh=8&annualUseKwh=4200"
        ).status_code
        == 404
    )


def test_site_field_validation_and_sql_shaped_input(client):
    csrf = login(client, "advisor@example.com")
    invalid = {**SITE, "latitude": 100}
    response = client.post(
        "/api/sites",
        json=invalid,
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 422
    assert "latitude" in response.json()["fieldErrors"]

    sql_shaped = {**SITE, "clientName": "'; DROP TABLE sites; --"}
    created = client.post(
        "/api/sites",
        json=sql_shaped,
        headers={"X-CSRF-Token": csrf},
    )
    assert created.status_code == 201
    assert client.get("/api/sites").status_code == 200


def test_roof_area_is_optional(client):
    csrf = login(client, "advisor@example.com")
    fields = {key: value for key, value in SITE.items() if key != "roofAreaM2"}
    response = client.post(
        "/api/sites",
        json=fields,
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 201
    assert response.json()["roofAreaM2"] is None
