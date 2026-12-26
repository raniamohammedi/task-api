import sqlite3

import pytest
from fastapi.testclient import TestClient

from task_api.main import create_app


@pytest.fixture
def database(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture
def client(database):
    return TestClient(create_app(database))


def log_in(client, email="rania@example.com"):
    data = {"email": email, "password": "correct horse"}
    client.post("/users", json=data)
    token = client.post("/sessions", json=data).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_register_validates_input_and_rejects_duplicates(client):
    good = {"email": "a@example.com", "password": "long enough"}
    assert client.post("/users", json=good).status_code == 201
    assert client.post("/users", json=good | {"email": "A@Example.com"}).status_code == 409
    assert client.post("/users", json=good | {"password": "short"}).status_code == 422
    assert client.post("/users", json=good | {"email": "not-an-email"}).status_code == 422


def test_wrong_password_and_unknown_email_look_the_same(client):
    log_in(client)
    wrong = client.post("/sessions", json={"email": "rania@example.com", "password": "incorrect"})
    unknown = client.post("/sessions", json={"email": "nobody@example.com", "password": "incorrect"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_tasks_need_a_valid_token(client):
    assert client.get("/tasks").status_code == 401
    assert client.get("/tasks", headers={"Authorization": "Bearer fake"}).status_code == 401


def test_logout_and_expiry_end_the_session(client, database):
    first, second = log_in(client), log_in(client)
    assert client.delete("/sessions", headers=first).status_code == 204
    assert client.get("/tasks", headers=first).status_code == 401
    assert client.get("/tasks", headers=second).status_code == 200
    connection = sqlite3.connect(database)
    with connection:
        connection.execute("UPDATE sessions SET expires_at = '2000-01-01'")
    connection.close()
    assert client.get("/tasks", headers=second).status_code == 401


def test_task_life_cycle(client):
    headers = log_in(client)
    task = client.post("/tasks", json={"title": " Report ", "due": "2027-01-20"}, headers=headers).json()
    assert task == {"id": 1, "title": "Report", "status": "todo", "due": "2027-01-20"}
    updated = client.put("/tasks/1", json={"title": "Report", "status": "done"}, headers=headers)
    assert updated.json()["status"] == "done"
    assert client.delete("/tasks/1", headers=headers).status_code == 204
    assert client.get("/tasks/1", headers=headers).status_code == 404


def test_users_cannot_reach_each_others_tasks(client):
    owner, other = log_in(client), log_in(client, "other@example.com")
    client.post("/tasks", json={"title": "Private"}, headers=owner)
    assert client.get("/tasks", headers=other).json() == []
    assert client.get("/tasks/1", headers=other).status_code == 404
    assert client.put("/tasks/1", json={"title": "Hacked"}, headers=other).status_code == 404
    assert client.delete("/tasks/1", headers=other).status_code == 404
    assert client.get("/tasks/1", headers=owner).json()["title"] == "Private"


def test_filter_sort_and_pagination(client):
    headers = log_in(client)
    for title, status, due in [("C", "todo", None), ("B", "done", "2027-02-01"), ("A", "todo", "2027-01-01")]:
        client.post("/tasks", json={"title": title, "status": status, "due": due}, headers=headers)

    def titles(**params):
        return [t["title"] for t in client.get("/tasks", params=params, headers=headers).json()]

    assert titles() == ["A", "B", "C"]
    assert titles(status="todo") == ["A", "C"]
    assert titles(limit=1, offset=1) == ["B"]
    assert client.get("/tasks", params={"limit": 1000}, headers=headers).status_code == 422
