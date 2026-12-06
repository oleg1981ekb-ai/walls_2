#!/usr/bin/env python3
"""Проверка целостности журнала решений и LOCK (V1–V5).

CLI: python scripts/verify_journal.py <stage_dir>
  stage_dir = out/stage_1 (или out/ — если decisions.jsonl лежит плоско)
"""
import hashlib
import json
import sys
from pathlib import Path

import yaml


def _find_project_root(start: Path) -> Path:
    p = start.resolve()
    for parent in [p, *p.parents]:
        if (parent / "pyproject.toml").is_file():
            return parent
    return p.parent


def _canonical_json(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


def _sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_obj(obj):
    return _sha256_text(_canonical_json(obj))


def _load_decisions(path):
    if not path.exists():
        return None
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def verify(stage_dir):
    stage_dir = Path(stage_dir)
    project_root = _find_project_root(stage_dir)

    decisions_path = stage_dir / "decisions.jsonl"
    lock_path = stage_dir / "LOCK"

    lines = []
    has_fail = False

    def emit(label, status, metric=""):
        nonlocal has_fail
        if status == "FAIL":
            has_fail = True
        lines.append(f"{label} {status}" + (f" ({metric})" if metric else ""))

    # ── V1 ──────────────────────────────────────────────
    decisions = _load_decisions(decisions_path)
    if decisions is None:
        emit("V1 decisions.jsonl readable:", "SKIP", "no file")
    else:
        emit("V1 decisions.jsonl readable:", "PASS", f"n={len(decisions)}")

    # ── V2 ──────────────────────────────────────────────
    if decisions is None or len(decisions) == 0:
        emit("V2 chain prev:", "SKIP", "no records")
    else:
        ok = True
        fail_at = -1
        for i, rec in enumerate(decisions):
            if i == 0:
                if rec.get("prev") is not None:
                    ok = False
                    fail_at = i
                    break
            else:
                expected = _sha256_text(_canonical_json(decisions[i - 1]))
                if rec.get("prev") != expected:
                    ok = False
                    fail_at = i
                    break
        if ok:
            emit("V2 chain prev:", "PASS", f"{len(decisions)} records")
        else:
            emit("V2 chain prev:", "FAIL", f"record {fail_at}")

    # ── V3 ──────────────────────────────────────────────
    lock = None
    if lock_path.exists():
        with open(lock_path, encoding="utf-8") as f:
            lock = json.load(f)

    if lock is None:
        for label in ("config_hash", "input_hash", "output_hash", "decisions_count"):
            emit(f"V3 LOCK.{label}:", "SKIP", "no LOCK")
    else:
        proj_path = project_root / "project.yaml"
        if proj_path.exists():
            with open(proj_path, encoding="utf-8") as f:
                config = yaml.safe_load(f)
            expected = _sha256_obj(config)
            actual = lock.get("config_hash")
            if actual == expected:
                emit("V3 LOCK.config_hash:", "PASS", "")
            else:
                emit("V3 LOCK.config_hash:", "FAIL", "hash mismatch")
        else:
            emit("V3 LOCK.config_hash:", "SKIP", "no project.yaml")

        v0_path = project_root / "out" / "walls_v0.json"
        flags_path = project_root / "out" / "flags.json"
        if v0_path.exists() and flags_path.exists():
            v0_bytes = v0_path.read_bytes()
            flags_bytes = flags_path.read_bytes()
            expected = _sha256_text((v0_bytes + flags_bytes).decode("utf-8", errors="replace"))
            actual = lock.get("input_hash")
            if actual == expected:
                emit("V3 LOCK.input_hash:", "PASS", "")
            else:
                emit("V3 LOCK.input_hash:", "FAIL", "hash mismatch")
        else:
            emit("V3 LOCK.input_hash:", "SKIP", "no input files")

        v1_path = project_root / "out" / "walls_v1.0.json"
        if v1_path.exists():
            walls = json.loads(v1_path.read_text(encoding="utf-8"))
            expected = _sha256_obj(walls)
            actual = lock.get("output_hash")
            if actual == expected:
                emit("V3 LOCK.output_hash:", "PASS", "")
            else:
                emit("V3 LOCK.output_hash:", "FAIL", "hash mismatch")
        else:
            emit("V3 LOCK.output_hash:", "SKIP", "no output file")

        if decisions is not None:
            expected = len(decisions)
            actual = lock.get("decisions_count")
            if actual == expected:
                emit("V3 LOCK.decisions_count:", "PASS", f"{expected} == {expected}")
            else:
                emit("V3 LOCK.decisions_count:", "FAIL", f"{actual} != {expected}")
        else:
            emit("V3 LOCK.decisions_count:", "SKIP", "no decisions")

    # ── V4 ──────────────────────────────────────────────
    if lock is None or decisions is None:
        emit("V4 LOCK.diff.removed:", "SKIP", "no LOCK or decisions")
    else:
        removed_count = sum(
            len(rec.get("payload", {}).get("remove", []))
            for rec in decisions
            if rec.get("action") == "not_wall"
        )
        actual = lock.get("diff", {}).get("removed")
        if actual == removed_count:
            emit("V4 LOCK.diff.removed:", "PASS", f"{removed_count} == {removed_count}")
        else:
            emit("V4 LOCK.diff.removed:", "FAIL", f"{actual} != {removed_count}")

    # ── V5 ──────────────────────────────────────────────
    if lock is None:
        emit("V5 LOCK.forced/comment:", "SKIP", "no LOCK")
    else:
        if lock.get("forced"):
            comment = lock.get("comment", "")
            if comment and len(comment) >= 20:
                emit("V5 LOCK.forced/comment:", "PASS", "")
            else:
                emit("V5 LOCK.forced/comment:", "FAIL", "comment too short or empty")
        else:
            emit("V5 LOCK.forced/comment:", "SKIP", "not forced")

    print(f"=== verify_journal: {stage_dir} ===")
    for line in lines:
        print(f"    {line}")
    result = "FAIL" if has_fail else "PASS"
    print(f"RESULT: {result}")
    return 0 if result == "PASS" else 1


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/verify_journal.py <stage_dir>")
        sys.exit(2)
    sys.exit(verify(sys.argv[1]))
