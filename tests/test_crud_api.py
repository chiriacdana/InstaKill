"""API tests for the CRUD endpoints: users, posts, follows, likes."""
import pytest
from fastapi.testclient import TestClient

from app.db import database
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    # A fresh empty database file, so the real instakill.db is not touched.
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    database.init_db()
    return TestClient(app)


def test_users_crud(client):
    created = client.post("/users", json={"username": "ana"})
    assert created.status_code == 201
    ana = created.json()
    assert ana["username"] == "ana" and ana["id"] > 0
    assert client.post("/users", json={"username": "ana"}).status_code == 409
    assert client.post("/users", json={"username": "  "}).status_code == 422
    client.post("/users", json={"username": "bogdan"})

    assert client.get(f"/users/{ana['id']}").json()["username"] == "ana"
    assert [u["username"] for u in client.get("/users").json()] == ["ana", "bogdan"]
    assert len(client.get("/users", params={"limit": 1, "offset": 1}).json()) == 1

    renamed = client.patch(f"/users/{ana['id']}", json={"username": "ana_m"})
    assert renamed.status_code == 200 and renamed.json()["username"] == "ana_m"
    assert client.patch(f"/users/{ana['id']}", json={"username": "bogdan"}).status_code == 409

    assert client.delete(f"/users/{ana['id']}").status_code == 204
    assert client.get(f"/users/{ana['id']}").status_code == 404
    assert client.delete(f"/users/{ana['id']}").status_code == 404


def test_posts_crud(client):
    author = client.post("/users", json={"username": "ana"}).json()["id"]
    created = client.post("/posts", json={"user_id": author, "content": "  hello  "})
    assert created.status_code == 201
    post = created.json()
    assert post["content"] == "hello" and post["user_id"] == author and post["created_at"]

    assert client.post("/posts", json={"user_id": author, "content": " "}).status_code == 422
    assert client.post("/posts", json={"user_id": author, "content": "x" * 281}).status_code == 422
    assert client.post("/posts", json={"user_id": 0, "content": "hi"}).status_code == 422
    assert client.post("/posts", json={"user_id": 999, "content": "hi"}).status_code == 404

    assert client.get(f"/posts/{post['id']}").json()["content"] == "hello"
    assert len(client.get("/posts", params={"user_id": author}).json()) == 1
    edited = client.patch(f"/posts/{post['id']}", json={"content": "edited"})
    assert edited.status_code == 200 and edited.json()["content"] == "edited"

    assert client.delete(f"/posts/{post['id']}").status_code == 204
    assert client.get(f"/posts/{post['id']}").status_code == 404


def test_follows_and_likes(client):
    ana = client.post("/users", json={"username": "ana"}).json()["id"]
    bob = client.post("/users", json={"username": "bob"}).json()["id"]
    post = client.post("/posts", json={"user_id": bob, "content": "hi"}).json()["id"]

    assert client.post("/follows", json={"follower_id": ana, "followee_id": bob}).status_code == 201
    assert client.post("/follows", json={"follower_id": ana, "followee_id": bob}).status_code == 200
    assert client.post("/follows", json={"follower_id": ana, "followee_id": ana}).status_code == 422
    assert client.post("/follows", json={"follower_id": ana, "followee_id": 999}).status_code == 404
    assert [u["id"] for u in client.get(f"/users/{ana}/following").json()] == [bob]
    assert [u["id"] for u in client.get(f"/users/{bob}/followers").json()] == [ana]

    liked = client.post("/likes", json={"user_id": ana, "post_id": post})
    assert liked.status_code == 201 and liked.json()["created_at"]
    again = client.post("/likes", json={"user_id": ana, "post_id": post})
    assert again.status_code == 200 and again.json()["created_at"] == liked.json()["created_at"]
    assert client.post("/likes", json={"user_id": ana, "post_id": 999}).status_code == 404

    assert client.delete(f"/likes/{ana}/{post}").status_code == 204
    assert client.delete(f"/likes/{ana}/{post}").status_code == 404
    assert client.delete(f"/follows/{ana}/{bob}").status_code == 204
    assert client.get(f"/users/{ana}/following").json() == []


def test_deleting_a_user_removes_their_posts_follows_and_likes(client):
    ana = client.post("/users", json={"username": "ana"}).json()["id"]
    bob = client.post("/users", json={"username": "bob"}).json()["id"]
    post = client.post("/posts", json={"user_id": ana, "content": "hi"}).json()["id"]
    client.post("/follows", json={"follower_id": bob, "followee_id": ana})
    client.post("/likes", json={"user_id": bob, "post_id": post})

    assert client.delete(f"/users/{ana}").status_code == 204
    assert client.get(f"/posts/{post}").status_code == 404
    assert client.get(f"/users/{bob}/following").json() == []
