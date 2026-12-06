"""Конфиг pytest для изоляции app-тестов от реального out/."""
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from walls_2 import app as app_mod
from walls_2 import common, s4_apply


@pytest.fixture
def isolated_client(tmp_path, monkeypatch):
    """TestClient с подменёнными путями на tmp_path (копит артефакты)."""
    out = tmp_path / "out"
    stage1 = out / "stage_1"
    stage1.mkdir(parents=True)

    # Копируем артефакты из реального out
    real_out = Path(common.ROOT) / "out"
    for name in ["walls_v0.json", "flags.json", "page.png"]:
        src = real_out / name
        if src.exists():
            shutil.copy2(src, out / name)
    lock_src = real_out / "stage_1" / "LOCK"
    if lock_src.exists():
        shutil.copy2(lock_src, stage1 / "LOCK")

    # project.yaml
    proj_src = Path(common.ROOT) / "project.yaml"
    if proj_src.exists():
        shutil.copy2(proj_src, tmp_path / "project.yaml")

    # Переопределяем модульные константы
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
