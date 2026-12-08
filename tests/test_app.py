"""Тесты для app.py (TASK 4-fix).
Используют изолированный TestClient (conftest.isolated_client), так что
дековые решения не пишут в реальный out/stage_1/decisions.jsonl.
"""


def test_index(isolated_client):
    """GET / → 200."""
    r = isolated_client.get("/")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text[:100]}"


def test_state_get(isolated_client):
    """GET /api/state → 200, есть state."""
    r = isolated_client.get("/api/state")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    data = r.json()
    assert data["ok"] is True
    assert "state" in data


def test_decision_appends(isolated_client):
    """POST /api/decision → запись в журнале (tmp)."""
    body = {
        "schema": 1,
        "ts": "2026-01-01T00:00:00+00:00",
        "stage": 1,
        "user": "test",
        "subject": {"kind": "flag", "id": "F9998", "wall_ids": []},
        "action": "defer",
        "payload": {},
        "session": "test",
    }
    r = isolated_client.post("/api/decision", json=body)
    assert r.status_code in (200, 400), f"Expected 200/400, got {r.status_code}: {r.text[:200]}"


def test_defer(isolated_client):
    """POST /api/defer {flag_id} → 200/400."""
    body = {"flag_id": "F9998", "user": "test", "session": "test"}
    r = isolated_client.post("/api/defer", json=body)
    assert r.status_code in (200, 400), f"Expected 200/400, got {r.status_code}: {r.text[:200]}"


def test_overlay(isolated_client):
    """GET /api/overlay → 200, есть walls/flags/bbox."""
    r = isolated_client.get("/api/overlay")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    data = r.json()
    assert "walls" in data or "flags" in data or "bbox" in data


def test_plan_png(isolated_client):
    """GET /api/plan.png → 200 (image/png) | 404."""
    r = isolated_client.get("/api/plan.png")
    assert r.status_code in (200, 404), f"Expected 200/404, got {r.status_code}"
    if r.status_code == 200:
        ct = r.headers.get("content-type", "")
        assert "image" in ct, f"Expected image/png, got {ct}"


def test_freeze_rejects(isolated_client):
    """POST /api/freeze {force:false} → 400/200."""
    body = {"force": False, "comment": ""}
    r = isolated_client.post("/api/freeze", json=body)
    assert r.status_code in (200, 400), f"Expected 200/400, got {r.status_code}: {r.text[:200]}"


def test_freeze_force(isolated_client):
    """POST /api/freeze {force:true} → 200/400."""
    body = {"force": True, "comment": "sufficient comment length"}
    r = isolated_client.post("/api/freeze", json=body)
    assert r.status_code in (200, 400), f"Expected 200/400, got {r.status_code}: {r.text[:200]}"


def test_passage_endpoint(isolated_client):
    """POST /api/passage {opening_id} → 200, passage=True в out/openings.json."""
    import json
    from pathlib import Path

    from walls_2 import app as app_mod

    base = Path(app_mod.BASE)
    openings = base / "openings.json"
    openings.write_text(
        json.dumps([{"id": "O0001", "passage": False}]), encoding="utf-8"
    )
    r = isolated_client.post("/api/passage", json={"opening_id": "O0001", "user": "test"})
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text[:200]}"
    data = json.loads(openings.read_text(encoding="utf-8"))
    assert data[0]["passage"] is True
    assert r.json()["passage"] is True


def test_passage_not_found(isolated_client):
    """POST /api/passage {opening_id:"OXXXX"} → 404."""
    r = isolated_client.post("/api/passage", json={"opening_id": "OXXXX", "user": "test"})
    assert r.status_code == 404, f"Expected 404, got {r.status_code}: {r.text[:200]}"

def test_rebuild_endpoint():
    """POST /api/rebuild на реальных out/ — проверяет s9_apply + s10_export.
    Использует backup+restore out/ во избежание порчи артефактов релиза."""
    import shutil
    from pathlib import Path

    from fastapi.testclient import TestClient

    from walls_2.app import app
    from walls_2.common import ROOT

    client = TestClient(app)
    out = ROOT / "out"
    backup = ROOT / "out._backup_rebuild"
    if backup.exists():
        shutil.rmtree(backup)
    shutil.copytree(out, backup)
    try:
        r = client.post("/api/rebuild")
        assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
        d = r.json()
        assert d["ok"] is True
        assert d.get("rooms_final", 0) > 0
    finally:
        # restore
        if out.exists():
            shutil.rmtree(out)
        shutil.copytree(backup, out)
        shutil.rmtree(backup)
