import pytest

LOGIN = {"email": "ann@example.com", "password": "password123"}


def new_chat(client, auth):
    return client.post("/api/conversations", json={"assistant_id": 1}, headers=auth).json()["id"]


def test_register_login_and_duplicates(client, register):
    register()
    dup = client.post("/api/auth/register", json={**LOGIN, "email": "ANN@example.com", "name": "x"})
    assert dup.status_code == 409
    assert client.post("/api/auth/login", json=LOGIN).status_code == 200
    assert client.post("/api/auth/login", json={**LOGIN, "password": "nope"}).status_code == 401
    assert client.post("/api/auth/login", json={**LOGIN, "email": "no@example.com"}).status_code == 401


@pytest.mark.parametrize("path", ["/me", "/conversations", "/memories", "/dashboard", "/voices", "/admin/users"])
def test_requires_login(client, path):
    assert client.get(f"/api{path}").status_code == 401
    assert client.get(f"/api{path}", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_password_limits(client):
    for password in ("short", "x" * 73):
        r = client.post("/api/auth/register", json={**LOGIN, "name": "A", "password": password})
        assert r.status_code == 422


def test_password_change_revokes_old_tokens(client, register):
    auth = register()
    body = {"current_password": "wrong", "new_password": "newpassword1"}
    assert client.post("/api/me/password", json=body, headers=auth).status_code == 400
    r = client.post("/api/me/password", json={**body, "current_password": "password123"}, headers=auth)
    assert client.get("/api/me", headers=auth).status_code == 401
    fresh = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/me", headers=fresh).status_code == 200


def test_preferences(client, register):
    auth = register()
    r = client.patch("/api/me", json={"speech_speed": 1.5, "language": "es"}, headers=auth)
    assert (r.json()["speech_speed"], r.json()["language"]) == (1.5, "es")
    for bad in ({"speech_speed": 9}, {"voice": "../../etc/passwd"}, {"name": "  "}):
        assert client.patch("/api/me", json=bad, headers=auth).status_code == 422
    # Privileges can't be set through the profile endpoint.
    assert client.patch("/api/me", json={"is_admin": True}, headers=auth).json()["is_admin"] is False


def test_conversations_and_memories_are_private(client, register):
    ann, bob = register(), register("bob@example.com")
    chat = new_chat(client, ann)
    url = f"/api/conversations/{chat}"
    assert client.get(url, headers=bob).status_code == 404
    assert client.patch(url, json={"title": "x"}, headers=bob).status_code == 404
    assert client.delete(url, headers=bob).status_code == 404
    assert client.get("/api/conversations", headers=bob).json() == []

    memory = client.post("/api/memories", json={"content": "Likes tea"}, headers=ann).json()["id"]
    assert client.get("/api/memories", headers=bob).json() == []
    assert client.delete(f"/api/memories/{memory}", headers=bob).status_code == 404

    assert client.patch(url, json={"title": "Trip 100%"}, headers=ann).json()["title"] == "Trip 100%"
    assert len(client.get("/api/conversations?q=100%25", headers=ann).json()) == 1
    assert client.get("/api/conversations?q=100_", headers=ann).json() == []
    assert client.delete(url, headers=ann).status_code == 204


def test_admin_access_and_user_management(client, register):
    ann, admin = register(), register("admin@example.com", admin=True)
    for path in ("users", "assistants", "analytics", "models"):
        assert client.get(f"/api/admin/{path}", headers=ann).status_code == 403
    users = client.get("/api/admin/users", headers=admin).json()
    ids = {u["email"]: u["id"] for u in users}
    ann_url, own_url = (f"/api/admin/users/{ids[e]}" for e in ("ann@example.com", "admin@example.com"))
    assert client.patch(own_url, json={"is_admin": False}, headers=admin).status_code == 400
    assert client.patch(ann_url, json={"is_active": False}, headers=admin).status_code == 200
    assert client.get("/api/me", headers=ann).status_code == 401
    assert client.post("/api/auth/login", json=LOGIN).status_code == 403
    assert client.delete(ann_url, headers=admin).status_code == 204


def test_admin_assistants(client, register):
    admin = register(admin=True)
    body = {"name": "Chef", "system_prompt": "Cook."}
    created = client.post("/api/admin/assistants", json=body, headers=admin).json()
    url = f"/api/admin/assistants/{created['id']}"
    assert client.post("/api/admin/assistants", json=body, headers=admin).status_code == 409
    client.put(url, json={**body, "is_active": False}, headers=admin)
    assert "Chef" not in [a["name"] for a in client.get("/api/assistants", headers=admin).json()]
    assert client.delete(url, headers=admin).status_code == 204
    new_chat(client, admin)
    assert client.delete("/api/admin/assistants/1", headers=admin).status_code == 409
