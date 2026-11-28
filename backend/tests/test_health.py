from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_structure() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["timezone"] == "Asia/Kolkata"
    assert payload["environment"] in {"development", "test", "production"}
    assert "database" in payload
    assert "server_time_ist" in payload
    assert "+05:30" in payload["server_time_ist"]
