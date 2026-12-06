"""Тесты для scripts/verify_release.py (3 теста)."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from verify_release import canonical_yaml, sha256_file, sha256_text, verify  # noqa: E402


def _write_manifest(release_dir: Path, manifest: dict) -> None:
    release_dir.mkdir(parents=True, exist_ok=True)
    manifest["signature"] = sha256_text(json.dumps(
        {k: v for k, v in manifest.items() if k != "signature"},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"),
    ))
    release_dir.joinpath("MANIFEST.json").write_text(json.dumps(manifest, indent=2))
    rel = release_dir.resolve()
    content = rel.joinpath("MANIFEST.json").read_bytes()
    rel.joinpath("MANIFEST.sha256").write_text(f"{hashlib.sha256(content).hexdigest()}  MANIFEST.json\n")


def test_verify_release_ok(tmp_path):
    release_dir = tmp_path / "out" / "release"
    release_dir.mkdir(parents=True)
    (release_dir / "plan_numbered.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    (release_dir / "rooms_count.xlsx").write_bytes(b"xlsx-fake")

    pdf_sha = sha256_file(ROOT / "input" / "sheet.pdf")
    cfg_sha = sha256_text(canonical_yaml(ROOT / "project.yaml"))
    code_ver = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()

    manifest = {
        "version": "1.0-mvp",
        "created_at": "2026-01-01T00:00:00Z",
        "user": "test",
        "pdf_sha256": pdf_sha,
        "config_hash": cfg_sha,
        "code_version": code_ver,
        "locks": {},
        "artifacts": {
            "plan_numbered.png": sha256_file(release_dir / "plan_numbered.png"),
            "rooms_count.xlsx": sha256_file(release_dir / "rooms_count.xlsx"),
        },
        "counts": {"total": 1, "by_type": {}, "verified": 0},
        "known_limitations": [],
    }
    _write_manifest(release_dir, manifest)
    assert verify(release_dir) == 0


def test_verify_release_bad_signature(tmp_path):
    release_dir = tmp_path / "out" / "release"
    release_dir.mkdir(parents=True)
    manifest = {
        "version": "1.0-mvp",
        "created_at": "2026-01-01T00:00:00Z",
        "user": "test",
        "pdf_sha256": "abc",
        "config_hash": "def",
        "code_version": "abc123",
        "locks": {},
        "artifacts": {},
        "counts": {"total": 0, "by_type": {}, "verified": 0},
        "known_limitations": [],
        "signature": "deadbeef" * 8,
    }
    release_dir.joinpath("MANIFEST.json").write_text(json.dumps(manifest))
    release_dir.joinpath("MANIFEST.sha256").write_text("deadbeef  MANIFEST.json\n")
    assert verify(release_dir) == 1


def test_verify_release_bad_artifact_hash(tmp_path):
    release_dir = tmp_path / "out" / "release"
    release_dir.mkdir(parents=True)
    (release_dir / "plan_numbered.png").write_bytes(b"\x89PNG\r\n\x1a\nwrong")

    manifest = {
        "version": "1.0-mvp",
        "created_at": "2026-01-01T00:00:00Z",
        "user": "test",
        "pdf_sha256": "abc",
        "config_hash": "def",
        "code_version": "abc123",
        "locks": {},
        "artifacts": {"plan_numbered.png": "0000" * 16},
        "counts": {"total": 0, "by_type": {}, "verified": 0},
        "known_limitations": [],
    }
    _write_manifest(release_dir, manifest)
    assert verify(release_dir) == 1