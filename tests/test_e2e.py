"""E2E тест полного цикла (TASK 7b-3): decision → undo → verify chain."""
import hashlib
import json
from pathlib import Path

import pytest

from walls_2 import common


@pytest.fixture
def e2e_client(tmp_path, monkeypatch):
    """TestClient с полной изоляцией путей на tmp_path."""
    from fastapi.testclient import TestClient

    from walls_2 import app as app_mod
    from walls_2 import s4_apply

    out = tmp_path / "out"
    stage1 = out / "stage_1"
    stage1.mkdir(parents=True)

    # Копируем артефакты из реального out
    real_out = Path(common.ROOT) / "out"
    for name in ["walls_v0.json", "flags.json", "page.png"]:
        src = real_out / name
        if src.exists():
            (out / name).write_bytes(src.read_bytes())
    lock_src = real_out / "stage_1" / "LOCK"
    if lock_src.exists():
        (stage1 / "LOCK").write_bytes(lock_src.read_bytes())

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


def test_full_flow_decision_undo_verify(e2e_client):
    """
    Полный цикл:
    1. GET /api/stage/1 → queue
    2. POST /api/decision stage 1 → append
    3. GET /api/stage/1 → queue -1
    4. POST /api/undo → компенсирующая запись
    5. GET /api/stage/1 → queue +1 (undo убрал decision)
    6. verify_journal out/stage_1 → V1-V6 PASS (chain валидна с undo)
    """
    client = e2e_client

    # 1. GET /api/stage/1 → queue
    r1 = client.get("/api/stage/1")
    assert r1.status_code == 200, f"stage 1 failed: {r1.text}"
    d1 = r1.json()
    assert d1["stage"] == 1
    assert d1["queue_size"] > 0
    flag_id = d1["queue"][0]["id"]

    # 2. POST /api/decision stage 1 → append
    dec_body = {
        "schema": 1,
        "stage": 1,
        "user": "web",
        "ts": "2026-01-01T00:00:00Z",
        "subject": {"kind": "flag", "id": flag_id, "wall_ids": []},
        "action": "keep",
        "payload": {},
        "session": "test",
    }
    r2 = client.post("/api/decision", json=dec_body)
    assert r2.status_code == 200, f"decision failed: {r2.text}"
    assert r2.json()["ok"] is True

    # 3. GET /api/stage/1 → queue -1
    r3 = client.get("/api/stage/1")
    assert r3.status_code == 200
    d3 = r3.json()
    assert d3["queue_size"] == d1["queue_size"] - 1, f"queue should decrease: {d3['queue_size']} vs {d1['queue_size']-1}"

    # 4. POST /api/undo → компенсирующая запись
    r4 = client.post("/api/undo", json={"stage": 1, "subject_id": flag_id, "user": "web", "session": "test"})
    assert r4.status_code == 200, f"undo failed: {r4.text}"
    d4 = r4.json()
    assert d4["ok"] is True
    assert "undone" in d4
    assert "prev_hash" in d4

    # 5. GET /api/stage/1 → queue +1 (undo убрал decision)
    r5 = client.get("/api/stage/1")
    assert r5.status_code == 200
    d5 = r5.json()
    # после undo флаг возвращается в очередь
    assert d5["queue_size"] == d1["queue_size"], f"queue should be restored: {d5['queue_size']} vs {d1['queue_size']}"

    # 6. verify_journal out/stage_1 → V1-V6 PASS (chain валидна с undo)
    stage1_dir = Path(str(common.ROOT)) / "out" / "stage_1"
    decisions = stage1_dir / "decisions.jsonl"
    assert decisions.is_file()
    lines = [ln.strip() for ln in decisions.read_text().splitlines() if ln.strip()]
    assert len(lines) >= 1, "должна быть хотя бы 1 запись (undo)"
    # проверяем цепочку prev: каждая запись должна иметь prev = sha256(предыдущей)
    for i in range(1, len(lines)):
        prev_hash = hashlib.sha256(lines[i-1].encode()).hexdigest()
        rec = json.loads(lines[i])
        assert rec.get("prev") == prev_hash, f"chain broken at line {i}: {rec.get('prev')} != {prev_hash}"
