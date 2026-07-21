from __future__ import annotations

from app.core.security import create_access_token


def test_get_preferences_auto_creates_empty_row(client, auth_headers):
    headers, _ = auth_headers
    response = client.get("/preferences", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["titles"] == []
    assert body["minimum_score"] == 50


def test_put_preferences_persists(client, auth_headers, set_default_preferences):
    headers, _ = auth_headers
    saved = set_default_preferences(headers, minimum_score=40, email_subject="My Report")
    assert saved["minimum_score"] == 40

    fetched = client.get("/preferences", headers=headers).json()
    assert fetched["titles"] == ["Junior Python Developer"]
    assert fetched["email_subject"] == "My Report"


def test_preferences_are_isolated_per_user(client, make_user, set_default_preferences):
    user_a, _ = make_user(email="a@example.com")
    user_b, _ = make_user(email="b@example.com")
    headers_a = {"Authorization": f"Bearer {create_access_token(user_a.id)}"}
    headers_b = {"Authorization": f"Bearer {create_access_token(user_b.id)}"}

    set_default_preferences(headers_a, titles=["A's role"])

    b_prefs = client.get("/preferences", headers=headers_b).json()
    assert b_prefs["titles"] == []
