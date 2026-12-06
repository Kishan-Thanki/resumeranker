from __future__ import annotations

from fastapi.testclient import TestClient

from console.api.app import create_app


def test_health_endpoint() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_frontend_is_served() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "ResumeRanker" in response.text


def test_frontend_assets_are_served() -> None:
    with TestClient(create_app()) as client:
        css = client.get("/styles.css")
        javascript = client.get("/app.js")

    assert css.status_code == 200
    assert javascript.status_code == 200
    assert "text/css" in css.headers["content-type"]
    assert "javascript" in javascript.headers["content-type"]


def test_terms_endpoint_returns_complete_notice() -> None:
    from console.legal import TERMS_MARKDOWN, TERMS_VERSION

    with TestClient(create_app()) as client:
        response = client.get("/api/terms")

    assert response.status_code == 200
    assert response.json()["version"] == TERMS_VERSION
    assert response.json()["notice"] == TERMS_MARKDOWN
    assert "<strong>ResumeRanker</strong>" in response.json()["html"]
    assert "<li>" in response.json()["html"]
    assert response.headers["cache-control"] == "no-store"
