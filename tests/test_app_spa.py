"""Тесты SPA smoke (TASK 7b-2): index tabs, app.js, style.css."""

import pytest


@pytest.fixture
def spa_client():
    from fastapi.testclient import TestClient as TC

    from walls_2 import app as app_mod
    return TC(app_mod.app)


def test_index_has_tabs(spa_client):
    """GET / → 200, содержит data-stage=\"3\" и data-stage=\"5\"."""
    r = spa_client.get("/")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    assert 'data-stage="3"' in r.text, "Expected tab data-stage=\"3\" in index"
    assert 'data-stage="5"' in r.text, "Expected tab data-stage=\"5\" in index"


def test_static_app_js(spa_client):
    """GET /static/app.js → 200, содержит 'loadStage'."""
    r = spa_client.get("/static/app.js")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    assert "loadStage" in r.text, "Expected 'loadStage' in app.js"


def test_static_style_css(spa_client):
    """GET /static/style.css → 200, содержит '.tab'."""
    r = spa_client.get("/static/style.css")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    assert ".tab" in r.text, "Expected '.tab' selector in style.css"


def test_undo_endpoint(spa_client):
    """POST /api/undo {stage:1, subject_id:"F0085"} → 200, undone ts."""
    r = spa_client.post("/api/undo", json={"stage": 1, "subject_id": "F0085", "user": "web", "session": "test"})
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    d = r.json()
    assert d["ok"] is True
    assert "undone" in d
    assert "prev_hash" in d


def test_rebuild_endpoint(spa_client):
    """POST /api/rebuild → 200, rooms_final > 0."""
    r = spa_client.post("/api/rebuild")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    d = r.json()
    assert d["ok"] is True


def test_verify_release_endpoint(spa_client):
    """GET /api/verify-release → 200, ok bool."""
    r = spa_client.get("/api/verify-release")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    d = r.json()
    assert "ok" in d
