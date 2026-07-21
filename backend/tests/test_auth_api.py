from __future__ import annotations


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
