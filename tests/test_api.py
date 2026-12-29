import time

from fastapi.testclient import TestClient

from backend import database, main


async def completed_result(task, progress_callback):
    return {
        "plan": ["Understand the request", "Prepare and review the result"],
        "result": f"Reviewed result for: {task}",
        "demo_mode": False,
    }


def wait_for_status(client, task_id, expected_status):
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        response = client.get(f"/api/tasks/{task_id}")
        assert response.status_code == 200
        task = response.json()
        if task["status"] == expected_status:
            return task
        time.sleep(0.01)
    raise AssertionError(f"Task did not reach status {expected_status!r}: {task}")


def test_create_status_and_history(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.sqlite3")
    monkeypatch.setattr(main, "run_agent", completed_result)

    with TestClient(main.app) as client:
        created = client.post("/api/tasks", json={"task": "Summarize renewable energy"})
        assert created.status_code == 202
        task = wait_for_status(client, created.json()["id"], "completed")
        assert task["progress"] == 100
        assert task["plan"] == ["Understand the request", "Prepare and review the result"]

        status = client.get(f"/api/tasks/{task['id']}")
        assert status.status_code == 200
        assert status.json()["result"] == "Reviewed result for: Summarize renewable energy"

        history = client.get("/api/history")
        assert history.status_code == 200
        assert history.json()[0]["id"] == task["id"]


def test_external_action_requires_approval(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "approval.sqlite3")
    monkeypatch.setattr(main, "run_agent", completed_result)

    with TestClient(main.app) as client:
        created = client.post("/api/tasks", json={"task": "Send an email thanking the team"})
        task = created.json()
        assert task["status"] == "awaiting_approval"
        assert task["requires_approval"] is True

        declined = client.post(
            f"/api/tasks/{task['id']}/approval",
            json={"approved": False},
        )
        assert declined.status_code == 200
        assert declined.json()["status"] == "cancelled"


def test_approval_allows_draft_preparation(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "approved.sqlite3")
    monkeypatch.setattr(main, "run_agent", completed_result)

    with TestClient(main.app) as client:
        created = client.post("/api/tasks", json={"task": "Publish a launch announcement"})
        task_id = created.json()["id"]
        response = client.post(
            f"/api/tasks/{task_id}/approval",
            json={"approved": True},
        )
        assert response.status_code == 200
        task = wait_for_status(client, task_id, "completed")
        assert task["approved"] is True


def test_not_found_and_history_limit_validation(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "validation.sqlite3")

    with TestClient(main.app) as client:
        assert client.get("/api/tasks/missing").status_code == 404
        assert client.get("/api/history?limit=0").status_code == 422
        assert client.post("/api/tasks", json={"task": "   "}).status_code == 422
