"""Тесты SPA smoke (TASK 7b-2): index tabs, app.js, style.css."""
from pathlib import Path

import pytest


@pytest.fixture
def spa_client(tmp_path, monkeypatch):
    """TestClient с полной изоляцией путей на tmp_path."""
    from fastapi.testclient import TestClient

    from walls_2 import app as app_mod
    from walls_2 import common, s4_apply

    out = tmp_path / "out"
    stage1 = out / "stage_1"
    stage1.mkdir(parents=True)
    real_out = Path(common.ROOT) / "out"
    for name in ["walls_v0.json", "flags.json", "page.png"]:
        src = real_out / name
        if src.exists():
            (out / name).write_bytes(src.read_bytes())
    lock_src = real_out / "stage_1" / "LOCK"
    if lock_src.exists():
        (stage1 / "LOCK").write_bytes(lock_src.read_bytes())
    dec_src = real_out / "stage_1" / "decisions.jsonl"
    if dec_src.exists():
        (stage1 / "decisions.jsonl").write_bytes(dec_src.read_bytes())

    # project.yaml
    proj_src = Path(common.ROOT) / "project.yaml"
    if proj_src.exists():
        (tmp_path / "project.yaml").write_bytes(proj_src.read_bytes())

    # Переопределяем константы
    monkeypatch.setattr(common, "OUT", out)
    monkeypatch.setattr(common, "ROOT", tmp_path)
    monkeypatch.setattr(s4_apply, "STAGE_1_DIR", stage1)
    monkeypatch.setattr(s4_apply, "DECISIONS_PATH", stage1 / "decisions.jsonl")
    monkeypatch.setattr(app_mod, "BASE", out)
    monkeypatch.setattr(app_mod, "STAGE_1_DIR", stage1)
    monkeypatch.setattr(app_mod, "DECISIONS_PATH", stage1 / "decisions.jsonl")
    monkeypatch.setattr(app_mod, "STATE_PATH", out / "state.json")
    monkeypatch.setattr(app_mod, "WALLS_V0_PATH", out / "walls_v0.json")
    monkeypatch.setattr(app_mod, "FLAGS_PATH", out / "flags.json")
    monkeypatch.setattr(app_mod, "LOCK_PATH", stage1 / "LOCK")

    return TestClient(app_mod.app)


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


def test_verify_release_endpoint(spa_client):
    """GET /api/verify-release → 200, ok bool."""
    r = spa_client.get("/api/verify-release")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    d = r.json()
    assert "ok" in d
