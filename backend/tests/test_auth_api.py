from __future__ import annotations


def test_signup_creates_account_and_returns_token(client):
    response = client.post("/auth/signup", json={"email": "new@example.com", "password": "a-strong-password"})
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert len(body["access_token"]) > 20

    # the token is real — it authenticates against /auth/me
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "new@example.com"


def test_signup_lowercases_email(client):
    client.post("/auth/signup", json={"email": "MiXedCase@Example.com", "password": "a-strong-password"})
    login = client.post("/auth/login", json={"email": "mixedcase@example.com", "password": "a-strong-password"})
    assert login.status_code == 200


def test_signup_rejects_duplicate_email(client, make_user):
    make_user(email="taken@example.com", password="whatever-password")
    response = client.post("/auth/signup", json={"email": "taken@example.com", "password": "a-strong-password"})
    assert response.status_code == 409


def test_signup_rejects_duplicate_email_case_insensitively(client, make_user):
    make_user(email="taken@example.com", password="whatever-password")
    response = client.post("/auth/signup", json={"email": "TAKEN@example.com", "password": "a-strong-password"})
    assert response.status_code == 409


def test_signup_rejects_short_password(client):
    response = client.post("/auth/signup", json={"email": "short@example.com", "password": "short1"})
    assert response.status_code == 422

    # and no account was actually created
    login = client.post("/auth/login", json={"email": "short@example.com", "password": "short1"})
    assert login.status_code == 401


def test_signup_then_login_with_new_account(client):
    client.post("/auth/signup", json={"email": "roundtrip@example.com", "password": "a-strong-password"})
    login = client.post("/auth/login", json={"email": "roundtrip@example.com", "password": "a-strong-password"})
    assert login.status_code == 200


def test_login_success(client, make_user):
    make_user(email="alice@example.com", password="correct-horse-1")
    response = client.post("/auth/login", json={"email": "alice@example.com", "password": "correct-horse-1"})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert len(body["access_token"]) > 20


def test_login_wrong_password_rejected(client, make_user):
    make_user(email="bob@example.com", password="right-password")
    response = client.post("/auth/login", json={"email": "bob@example.com", "password": "wrong-password"})
    assert response.status_code == 401


def test_login_unknown_email_rejected(client):
    response = client.post("/auth/login", json={"email": "nobody@example.com", "password": "whatever"})
    assert response.status_code == 401


def test_me_requires_authentication(client):
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_me_returns_current_user(client, auth_headers):
    headers, user = auth_headers
    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["email"] == user.email


def test_protected_route_rejects_garbage_token(client):
    response = client.get("/preferences", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401
