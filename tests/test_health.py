from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_endpoint_reports_pending_integrations() -> None:
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert "checks" in body
    assert body["checks"]["telegram"]["status"] == "unconfigured"
    assert body["checks"]["football_providers"]["status"] == "disabled"
    assert "database" in body["checks"]
    assert "redis" in body["checks"]
    assert "polymarket" in body["checks"]
