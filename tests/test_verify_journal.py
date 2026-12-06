"""Тесты для scripts/verify_journal.py (V1–V5)."""
import json
import subprocess
import sys
from pathlib import Path

import yaml

from walls_2.s4_apply import _canonical_json, _sha256_text

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "verify_journal.py"


def _make_rec():
    return {
        "schema": 1,
        "ts": "2026-12-05T00:00:00",
        "stage": 1,
        "user": "test",
        "subject": {"kind": "flag", "id": "F0001", "wall_ids": []},
        "action": "keep",
        "payload": {},
        "prev": None,
        "session": "test",
    }


def _apply_chain(records):
    prev = None
    for rec in records:
        rec["prev"] = prev
        prev = _sha256_text(_canonical_json(rec))
    return records


def _write_decisions(path, records):
    path.write_text(
        "".join(_canonical_json(r) + "\n" for r in records), encoding="utf-8"
    )


def _run(tmp_path):
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_verify_empty_stage(tmp_path):
    result = _run(tmp_path)
    assert result.returncode == 0
    assert "RESULT: PASS" in result.stdout
    assert "V1 decisions.jsonl readable: SKIP" in result.stdout


def test_verify_chain_ok(tmp_path):
    records = [_make_rec(), _make_rec(), _make_rec()]
    _apply_chain(records)
    _write_decisions(tmp_path / "decisions.jsonl", records)
    result = _run(tmp_path)
    assert result.returncode == 0
    assert "V2 chain prev: PASS (3 records)" in result.stdout


def test_verify_chain_broken(tmp_path):
    records = [_make_rec(), _make_rec(), _make_rec()]
    _apply_chain(records)
    records[2]["prev"] = "deadbeef"
    _write_decisions(tmp_path / "decisions.jsonl", records)
    result = _run(tmp_path)
    assert result.returncode == 1
    assert "V2 chain prev: FAIL (record 2)" in result.stdout


def test_verify_lock_config_hash(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    project_yaml = {"sheet": {"pdf": "input/sheet.pdf", "mm_per_pt": 35.2}, "walls": {"tolerance_pt": 0.6}}
    (tmp_path / "project.yaml").write_text(
        yaml.safe_dump(project_yaml, allow_unicode=True), encoding="utf-8"
    )
    loaded = yaml.safe_load((tmp_path / "project.yaml").read_text(encoding="utf-8"))
    good_hash = _sha256_text(_canonical_json(loaded))

    records = [_make_rec()]
    _apply_chain(records)
    _write_decisions(tmp_path / "decisions.jsonl", records)

    lock = {
        "config_hash": good_hash,
        "input_hash": "x",
        "output_hash": "x",
        "decisions_count": 1,
        "diff": {"removed": 0},
        "forced": False,
        "comment": "",
    }
    (tmp_path / "LOCK").write_text(json.dumps(lock), encoding="utf-8")
    result = _run(tmp_path)
    assert "V3 LOCK.config_hash: PASS" in result.stdout

    lock["config_hash"] = "badhash"
    (tmp_path / "LOCK").write_text(json.dumps(lock), encoding="utf-8")
    result = _run(tmp_path)
    assert result.returncode == 1
    assert "V3 LOCK.config_hash: FAIL" in result.stdout
