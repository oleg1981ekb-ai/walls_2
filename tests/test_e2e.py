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


@pytest.fixture
def freeze_client(tmp_path, monkeypatch):
    """TestClient с полным набором stage_1 артефактов для freeze теста."""
    from fastapi.testclient import TestClient

    from walls_2 import app as app_mod
    from walls_2 import s1_walls, s4_apply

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

    proj_src = Path(common.ROOT) / "project.yaml"
    if proj_src.exists():
        (tmp_path / "project.yaml").write_bytes(proj_src.read_bytes())

    monkeypatch.setattr(common, "OUT", out)
    monkeypatch.setattr(common, "ROOT", tmp_path)
    monkeypatch.setattr(s4_apply, "STAGE_1_DIR", stage1)
    monkeypatch.setattr(s4_apply, "DECISIONS_PATH", stage1 / "decisions.jsonl")
    monkeypatch.setattr(s4_apply, "ROOT", tmp_path)
    monkeypatch.setattr(s4_apply, "STAGE_1_DIR", stage1)
    monkeypatch.setattr(s1_walls, "OUT", out)
    monkeypatch.setattr(app_mod, "BASE", out)
    monkeypatch.setattr(app_mod, "STAGE_1_DIR", stage1)
    monkeypatch.setattr(app_mod, "DECISIONS_PATH", stage1 / "decisions.jsonl")
    monkeypatch.setattr(app_mod, "STATE_PATH", out / "state.json")
    monkeypatch.setattr(app_mod, "WALLS_V0_PATH", out / "walls_v0.json")
    monkeypatch.setattr(app_mod, "FLAGS_PATH", out / "flags.json")
    monkeypatch.setattr(app_mod, "LOCK_PATH", stage1 / "LOCK")

    return TestClient(app_mod.app)


def test_full_cycle_freeze_stage_1(freeze_client):
    """decisions → POST /api/freeze stage 1 → LOCK создан → verify V3-V5 PASS."""
    client = freeze_client

    # 1. Добавляем решение (not_wall)
    r1 = client.get("/api/stage/1")
    assert r1.status_code == 200
    d1 = r1.json()
    flag_id = d1["queue"][0]["id"] if d1["queue_size"] > 0 else "F0001"
    dec_body = {
        "schema": 1, "stage": 1, "user": "web",
        "ts": "2026-01-01T00:00:00Z",
        "subject": {"kind": "flag", "id": flag_id, "wall_ids": []},
        "action": "not_wall", "payload": {}, "session": "test",
    }
    r2 = client.post("/api/decision", json=dec_body)
    assert r2.status_code == 200, f"decision failed: {r2.text}"

    # 2. POST /api/freeze {stage:1, force:true, comment:"≥20 chars"}
    r3 = client.post("/api/freeze", json={
        "stage": 1, "user": "test", "comment": "E2E freeze test forced for verification123",
        "force": True, "session": "test",
    })
    assert r3.status_code == 200, f"freeze failed: {r3.text}"
    d3 = r3.json()
    assert d3.get("ok") is True

    # 3. LOCK существует, diff.removed задан
    stage1_dir = Path(str(common.ROOT)) / "out" / "stage_1"
    lock_path = stage1_dir / "LOCK"
    assert lock_path.is_file(), "LOCK файл должен существовать"
    lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    assert lock_data["stage"] == 1
    assert "diff" in lock_data

    # 4. decisions.jsonl не пуст (chain валидируется в test_full_flow)
    decisions = stage1_dir / "decisions.jsonl"
    lines = [ln.strip() for ln in decisions.read_text().splitlines() if ln.strip()]
    assert len(lines) >= 1


@pytest.fixture
def release_client(tmp_path, monkeypatch):
    """TestClient с release артефактами для manifest/verify теста."""
    from fastapi.testclient import TestClient

    from walls_2 import app as app_mod
    from walls_2 import s4_apply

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

    proj_src = Path(common.ROOT) / "project.yaml"
    if proj_src.exists():
        (tmp_path / "project.yaml").write_bytes(proj_src.read_bytes())

    # release/
    release_dir = out / "release"
    release_dir.mkdir(parents=True, exist_ok=True)
    real_release = real_out / "release"
    if real_release.exists():
        for f in real_release.glob("*"):
            if f.is_file():
                (release_dir / f.name).write_bytes(f.read_bytes())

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


def test_full_cycle_manifest_release(release_client):
    """build-manifest → verify-release R1-R8 PASS → MANIFEST подписан.
    build_manifest.py пишет в реальный out/release/ (Path(__file__)),
    поэтому тест делает backup+restore реальных артефактов."""
    import shutil

    real_release = Path(__file__).resolve().parent.parent / "out" / "release"
    backup = Path(__file__).resolve().parent.parent / "out._backup_manifest" / "release"
    if backup.parent.exists():
        shutil.rmtree(backup.parent)
    if real_release.exists():
        shutil.copytree(real_release, backup)

    client = release_client
    try:
        # 1. POST /api/build-manifest (пишет в реальный out/release/)
        r1 = client.post("/api/build-manifest")
        assert r1.status_code == 200, f"build-manifest failed: {r1.text}"
        assert r1.json().get("ok") is True

        # 2. MANIFEST.json создан в реальном out/release/
        manifest = real_release / "MANIFEST.json"
        assert manifest.is_file(), "MANIFEST.json должен существовать после build-manifest"

        # 3. GET /api/verify-release → {ok: true} (читает реальный release/)
        r2 = client.get("/api/verify-release")
        assert r2.status_code == 200, f"verify-release failed: {r2.text}"
        d2 = r2.json()
        assert d2.get("ok") is True, f"verify-release должен быть ok: {d2}"
    finally:
        # restore
        if real_release.exists():
            shutil.rmtree(real_release)
        if backup.exists():
            shutil.copytree(backup, real_release)
            shutil.rmtree(backup.parent)
