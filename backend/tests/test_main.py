from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_returns_project_info_and_status() -> None:
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["project"] == "IntelliDesk X"
    assert payload["status"] == "ok"
    assert "version" in payload
    assert "environment" in payload


def test_health_check_returns_healthy() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_cors_allows_configured_origin() -> None:
    origin = "http://localhost:5173"
    response = client.get("/health", headers={"Origin": origin})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == origin
