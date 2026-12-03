def register(client, email="advisor@example.com", password="StrongPassword-123"):
    return client.post(
        "/api/register",
        json={"email": email, "password": password},
    )


def test_register_login_me_and_logout_use_cookie_and_csrf(client):
    response = register(client)
    assert response.status_code == 201
    assert response.json()["email"] == "advisor@example.com"
    csrf_token = response.json()["csrfToken"]
    cookie = response.cookies.get("solar_session")
    assert cookie
    assert response.headers["set-cookie"].lower().find("httponly") >= 0
    assert "samesite=lax" in response.headers["set-cookie"].lower()

    assert client.get("/api/me").json() == {"email": "advisor@example.com"}

    logout_without_csrf = client.post("/api/logout")
    assert logout_without_csrf.status_code == 403
    logout = client.post("/api/logout", headers={"X-CSRF-Token": csrf_token})
    assert logout.status_code == 204
    assert client.get("/api/me").status_code == 401

    login = client.post(
        "/api/login",
        json={"email": "ADVISOR@example.com", "password": "StrongPassword-123"},
    )
    assert login.status_code == 200
    assert login.json()["csrfToken"]
    assert client.get("/api/me").json() == {"email": "advisor@example.com"}


def test_duplicate_registration_and_wrong_credentials(client):
    assert register(client).status_code == 201
    duplicate = register(client, email="ADVISOR@example.com")
    assert duplicate.status_code == 409

    wrong = client.post(
        "/api/login",
        json={"email": "advisor@example.com", "password": "WrongPassword-123"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["message"] == "Invalid email or password"
    assert "advisor@example.com" not in wrong.text


def test_validation_error_is_field_specific(client):
    response = client.post(
        "/api/register",
        json={"email": "not-an-email", "password": "short"},
    )
    assert response.status_code == 422
    assert "email" in response.json()["fieldErrors"]
    assert "password" in response.json()["fieldErrors"]


def test_auth_throttling_returns_429(client):
    for _ in range(10):
        response = client.post(
            "/api/login",
            json={"email": "missing@example.com", "password": "WrongPassword-123"},
        )
    assert response.status_code == 429


def test_unknown_api_paths_return_json_not_spa_content(client):
    response = client.get("/api/unknown")
    assert response.status_code == 404
    assert response.json() == {"message": "API route not found"}
    assert response.headers["x-content-type-options"] == "nosniff"
