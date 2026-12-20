"""Tests for task CRUD, user scoping, pagination, and validation."""


def _create_task(client, headers, **overrides):
    payload = {"title": "Write the report"}
    payload.update(overrides)
    response = client.post("/tasks", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_task_applies_defaults(client, auth_headers):
    task = _create_task(client, auth_headers)
    assert task["title"] == "Write the report"
    assert task["completed"] is False
    assert task["priority"] == "medium"
    assert task["description"] is None
    assert task["due_date"] is None
    assert task["created_at"] and task["updated_at"]


def test_create_task_with_all_fields(client, auth_headers):
    task = _create_task(
        client,
        auth_headers,
        title="Ship release",
        description="Tag v1.0.0 and publish notes",
        priority="high",
        due_date="2026-12-31",
    )
    assert task["priority"] == "high"
    assert task["due_date"] == "2026-12-31"
    assert task["description"] == "Tag v1.0.0 and publish notes"


def test_create_task_without_token_returns_401(client):
    response = client.post("/tasks", json={"title": "Nope"})
    assert response.status_code == 401


def test_create_task_blank_title_returns_422(client, auth_headers):
    response = client.post(
        "/tasks", json={"title": "   "}, headers=auth_headers
    )
    assert response.status_code == 422


def test_create_task_invalid_priority_returns_422(client, auth_headers):
    response = client.post(
        "/tasks",
        json={"title": "Task", "priority": "urgent"},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_list_tasks_only_returns_own_tasks(
    client, auth_headers, other_headers
):
    _create_task(client, auth_headers, title="Alice task")
    _create_task(client, other_headers, title="Bob task")

    response = client.get("/tasks", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [item["title"] for item in body["items"]] == ["Alice task"]


def test_list_tasks_pagination(client, auth_headers):
    for i in range(5):
        _create_task(client, auth_headers, title=f"Task {i}")

    first_page = client.get(
        "/tasks", params={"limit": 2, "offset": 0}, headers=auth_headers
    ).json()
    assert first_page["total"] == 5
    assert first_page["limit"] == 2
    assert first_page["offset"] == 0
    assert len(first_page["items"]) == 2

    last_page = client.get(
        "/tasks", params={"limit": 2, "offset": 4}, headers=auth_headers
    ).json()
    assert len(last_page["items"]) == 1

    # Pages must not overlap.
    first_ids = {item["id"] for item in first_page["items"]}
    last_ids = {item["id"] for item in last_page["items"]}
    assert first_ids.isdisjoint(last_ids)


def test_list_tasks_invalid_pagination_returns_422(client, auth_headers):
    assert (
        client.get(
            "/tasks", params={"limit": 0}, headers=auth_headers
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/tasks", params={"limit": 101}, headers=auth_headers
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/tasks", params={"offset": -1}, headers=auth_headers
        ).status_code
        == 422
    )


def test_list_tasks_completed_and_search_filters(client, auth_headers):
    _create_task(client, auth_headers, title="Buy milk", completed=True)
    _create_task(client, auth_headers, title="Buy eggs")
    _create_task(client, auth_headers, title="Call mom")

    done = client.get(
        "/tasks", params={"completed": True}, headers=auth_headers
    ).json()
    assert [item["title"] for item in done["items"]] == ["Buy milk"]

    search = client.get(
        "/tasks", params={"search": "buy"}, headers=auth_headers
    ).json()
    assert search["total"] == 2


def test_get_task_by_id(client, auth_headers):
    created = _create_task(client, auth_headers)
    response = client.get(f"/tasks/{created['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_get_other_users_task_returns_404(
    client, auth_headers, other_headers
):
    created = _create_task(client, auth_headers)
    response = client.get(f"/tasks/{created['id']}", headers=other_headers)
    assert response.status_code == 404


def test_get_nonexistent_task_returns_404(client, auth_headers):
    response = client.get("/tasks/999999", headers=auth_headers)
    assert response.status_code == 404


def test_put_replaces_task(client, auth_headers):
    created = _create_task(
        client, auth_headers, description="old", priority="high"
    )
    response = client.put(
        f"/tasks/{created['id']}",
        json={"title": "Replaced", "completed": True},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Replaced"
    assert body["completed"] is True
    # Omitted fields reset to their defaults on a full replace.
    assert body["description"] is None
    assert body["priority"] == "medium"


def test_patch_updates_only_sent_fields(client, auth_headers):
    created = _create_task(
        client, auth_headers, description="keep me", priority="low"
    )
    response = client.patch(
        f"/tasks/{created['id']}",
        json={"completed": True},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["completed"] is True
    assert body["title"] == created["title"]
    assert body["description"] == "keep me"
    assert body["priority"] == "low"


def test_update_other_users_task_returns_404(
    client, auth_headers, other_headers
):
    created = _create_task(client, auth_headers)
    put = client.put(
        f"/tasks/{created['id']}",
        json={"title": "Hijacked"},
        headers=other_headers,
    )
    patch = client.patch(
        f"/tasks/{created['id']}",
        json={"completed": True},
        headers=other_headers,
    )
    assert put.status_code == 404
    assert patch.status_code == 404


def test_delete_task_returns_204_then_404(client, auth_headers):
    created = _create_task(client, auth_headers)
    response = client.delete(f"/tasks/{created['id']}", headers=auth_headers)
    assert response.status_code == 204
    assert response.content == b""
    follow_up = client.get(f"/tasks/{created['id']}", headers=auth_headers)
    assert follow_up.status_code == 404


def test_delete_other_users_task_returns_404(
    client, auth_headers, other_headers
):
    created = _create_task(client, auth_headers)
    response = client.delete(f"/tasks/{created['id']}", headers=other_headers)
    assert response.status_code == 404
    # The task still exists for its owner.
    assert (
        client.get(f"/tasks/{created['id']}", headers=auth_headers).status_code
        == 200
    )
