"""Тесты для app.py (TASK 7b-1): /api/stage/<n>, decision 3-5, /api/overlay?stage, freeze 3-5."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def stage_client(tmp_path, monkeypatch):
    """TestClient с подменой путей на tmp_path + артефакты stage_3/4/5."""
    from walls_2 import app as app_mod
    from walls_2 import common

    out = tmp_path / "out"
    stage1 = out / "stage_1"
    stage1.mkdir(parents=True)
    # stage_3/4/5 директории
    for n in (3, 4, 5):
        (out / f"stage_{n}").mkdir(parents=True)

    # Артефакты для stage 3-5
    (out / "openings.json").write_text(
        json.dumps([{"id": "O0001", "wall_ids": [], "mark": 0, "geom": {}, "passage": False}],
                   ensure_ascii=False), encoding="utf-8",
    )
    (out / "rooms_contours.json").write_text(
        json.dumps([{"id": "R001", "area_m2": 10.0, "bbox": [0, 0, 10, 10],
                      "polygon": [[0, 0], [10, 0], [10, 10], [0, 10]], "fragment": False}],
                   ensure_ascii=False), encoding="utf-8",
    )
    (out / "rooms_typed.json").write_text(
        json.dumps([{"id": "R001", "area_m2": 10.0, "type": "Санузел", "why": [], "confidence": "высокая"}],
                   ensure_ascii=False), encoding="utf-8",
    )

    # project.yaml
    proj_src = Path(__file__).resolve().parent.parent / "project.yaml"
    if proj_src.exists():
        (tmp_path / "project.yaml").write_text(proj_src.read_text(encoding="utf-8"), encoding="utf-8")

    # Копируем артефакты из реального out (walls_v0, flags)
    real_out = Path(common.ROOT) / "out"
    for name in ["walls_v0.json", "flags.json"]:
        src = real_out / name
        if src.exists():
            (out / name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    # Переопределяем константы (как conftest.isolated_client)
    monkeypatch.setattr(app_mod, "BASE", out)
    monkeypatch.setattr(app_mod, "STAGE_1_DIR", stage1)
    monkeypatch.setattr(app_mod, "DECISIONS_PATH", stage1 / "decisions.jsonl")
    monkeypatch.setattr(app_mod, "STATE_PATH", out / "state.json")
    monkeypatch.setattr(app_mod, "WALLS_V0_PATH", out / "walls_v0.json")
    monkeypatch.setattr(app_mod, "FLAGS_PATH", out / "flags.json")
    monkeypatch.setattr(app_mod, "LOCK_PATH", stage1 / "LOCK")
    monkeypatch.setattr(common, "OUT", out)
    monkeypatch.setattr(common, "ROOT", tmp_path)

    return TestClient(app_mod.app)


def test_stage3_state(stage_client):
    """GET /api/stage/3 → 200, openings_total=1."""
    r = stage_client.get("/api/stage/3")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    data = r.json()
    assert data["stage"] == 3
    assert data["openings_total"] == 1
    assert data["queue_size"] == 1


def test_stage4_state(stage_client):
    """GET /api/stage/4 → 200, rooms_total=1."""
    r = stage_client.get("/api/stage/4")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    data = r.json()
    assert data["stage"] == 4
    assert data["rooms_total"] == 1
    assert data["queue_size"] == 1


def test_stage5_state(stage_client):
    """GET /api/stage/5 → 200, rooms_total=1."""
    r = stage_client.get("/api/stage/5")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    data = r.json()
    assert data["stage"] == 5
    assert data["rooms_total"] == 1


def test_decision_stage3_passage(stage_client):
    """POST /api/decision {stage:3, opening O0001, passage} → 200, openings.json обновлён."""
    r = stage_client.post(
        "/api/decision",
        json={"schema": 1, "stage": 3, "user": "test", "ts": "2026-01-01T00:00:00Z",
              "subject": {"kind": "opening", "id": "O0001"},
              "action": "passage", "payload": {}, "session": "test"},
    )
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    data = r.json()
    assert data["ok"] is True
    # openings.json должен обновиться
    from walls_2 import common
    opens_data = json.loads((common.OUT / "openings.json").read_text(encoding="utf-8"))
    assert opens_data[0]["passage"] is True


def test_decision_stage3_defer(stage_client):
    """POST /api/decision stage 3 action='defer' → 200."""
    r = stage_client.post(
        "/api/decision",
        json={"schema": 1, "stage": 3, "user": "test", "ts": "2026-01-01T00:00:00Z",
              "subject": {"kind": "opening", "id": "O0001"},
              "action": "defer", "payload": {}, "session": "test"},
    )
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"


def test_decision_stage4_confirm(stage_client):
    """POST /api/decision stage 4 action='confirm' → 200."""
    r = stage_client.post(
        "/api/decision",
        json={"schema": 1, "stage": 4, "user": "test", "ts": "2026-01-01T00:00:00Z",
              "subject": {"kind": "room", "id": "R001"},
              "action": "confirm", "payload": {}, "session": "test"},
    )
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"


def test_decision_stage4_merge(stage_client):
    """POST /api/decision stage 4 action='merge', payload:{merge_with:'R002'} → 200."""
    r = stage_client.post(
        "/api/decision",
        json={"schema": 1, "stage": 4, "user": "test", "ts": "2026-01-01T00:00:00Z",
              "subject": {"kind": "room", "id": "R001"},
              "action": "merge", "payload": {"merge_with": "R002"}, "session": "test"},
    )
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"


def test_decision_stage5_select_type(stage_client):
    """POST /api/decision stage 5 action='select_type', payload:{type:'Санузел'} → 200."""
    r = stage_client.post(
        "/api/decision",
        json={"schema": 1, "stage": 5, "user": "test", "ts": "2026-01-01T00:00:00Z",
              "subject": {"kind": "room", "id": "R001"},
              "action": "select_type", "payload": {"type": "Санузел"}, "session": "test"},
    )
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"


def test_decision_stage5_bad_type(stage_client):
    """POST /api/decision stage 5 bad type → 400."""
    r = stage_client.post(
        "/api/decision",
        json={"schema": 1, "stage": 5, "user": "test", "ts": "2026-01-01T00:00:00Z",
              "subject": {"kind": "room", "id": "R001"},
              "action": "select_type", "payload": {"type": "Неверный тип"}, "session": "test"},
    )
    assert r.status_code == 400, f"Expected 400, got {r.status_code}: {r.text}"
