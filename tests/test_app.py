import pytest
import app as module

@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "DB_PATH", tmp_path / "test.db")
    module.init_db()
    module.app.config.update(TESTING=True)
    with module.app.test_client() as client:
        yield client

def test_health(client):
    assert client.get("/api/health").json["status"] == "ok"

def test_dashboard_has_seed_data(client):
    data = client.get("/api/dashboard").json
    assert data["metrics"]["total"] >= 4
    assert len(data["tasks"]) >= 4

def test_analyse_request(client):
    response = client.post("/api/analyse", json={
        "title": "Urgent laptop access",
        "description": "New employee needs system access today."
    })
    assert response.status_code == 200
    assert response.json["department"] == "IT"
    assert response.json["priority"] == "Critical"
    assert len(response.json["workflow"]) >= 3

def test_create_update_delete_task(client):
    created = client.post("/api/tasks", json={
        "title": "Prepare vendor report",
        "description": "Compile vendor delivery performance for the weekly review."
    })
    assert created.status_code == 201
    task_id = created.json["task"]["id"]
    updated = client.patch(f"/api/tasks/{task_id}", json={"status": "In Progress"})
    assert updated.status_code == 200
    assert updated.json["task"]["status"] == "In Progress"
    deleted = client.delete(f"/api/tasks/{task_id}")
    assert deleted.status_code == 200
    assert deleted.json["deleted"] is True

def test_validation_rejects_short_request(client):
    response = client.post("/api/tasks", json={"title": "No", "description": "Short"})
    assert response.status_code == 400
