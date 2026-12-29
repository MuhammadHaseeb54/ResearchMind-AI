"""Integration tests for the FastAPI REST API serving the Next.js frontend."""

from __future__ import annotations

from fastapi.testclient import TestClient

from api.server import app


def test_fastapi_health_dashboard_and_settings():
    client = TestClient(app)

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_dash = client.get("/api/dashboard")
    assert r_dash.status_code == 200
    assert "stats" in r_dash.json()

    r_settings = client.get("/api/settings")
    assert r_settings.status_code == 200
    data = r_settings.json()
    assert len(data["models"]) >= 3
    assert len(data["assistant_modes"]) == 10
    assert len(data["summary_styles"]) == 6
