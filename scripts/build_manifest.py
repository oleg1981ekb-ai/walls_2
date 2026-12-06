#!/usr/bin/env python3
"""Build release MANIFEST.json in out/release/.

MANIFEST contains: version, created_at, user, pdf_sha256, config_hash,
code_version, locks, artifacts, counts, known_limitations, signature.
"""
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
RELEASE = OUT / "release"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def canonical_yaml(path: Path) -> str:
    import yaml
    data = yaml.safe_load(path.read_text())
    return yaml.dump(data, sort_keys=True, allow_unicode=True)


def run() -> int:
    RELEASE.mkdir(parents=True, exist_ok=True)

    # version
    version = "1.0-mvp"
    created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    user = os.getenv("USER") or os.getenv("USERNAME") or "unknown"

    # pdf_sha256
    pdf_path = ROOT / "input" / "sheet.pdf"
    pdf_sha = sha256_file(pdf_path) if pdf_path.is_file() else "MISSING"

    # config_hash
    cfg_path = ROOT / "project.yaml"
    config_hash = sha256_text(canonical_yaml(cfg_path)) if cfg_path.is_file() else "MISSING"

    # code_version
    git_rev = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()

    # locks
    locks = {}
    for stage in range(1, 8):
        lock_path = OUT / f"stage_{stage}" / "LOCK"
        if lock_path.is_file():
            locks[f"stage_{stage}"] = sha256_file(lock_path)

    # artifacts
    artifact_files = {
        "rooms_count.xlsx": OUT / "rooms_count.xlsx",
        "plan_numbered.png": OUT / "plan_numbered.png",
        "rooms_final.json": OUT / "rooms_final.json",
        "openings.json": OUT / "openings.json",
        "rooms_contours.json": OUT / "rooms_contours.json",
        "rooms_typed.json": OUT / "rooms_typed.json",
    }
    artifacts = {}
    for name, path in artifact_files.items():
        if path.is_file():
            artifacts[name] = sha256_file(path)
        else:
            artifacts[name] = "MISSING"

    # counts
    rooms = []
    if (OUT / "rooms_final.json").is_file():
        rooms = json.loads((OUT / "rooms_final.json").read_text())
    by_type = {}
    for r in rooms:
        by_type[r["type"]] = by_type.get(r["type"], 0) + 1
    counts = {
        "total": len(rooms),
        "by_type": by_type,
        "verified": sum(1 for r in rooms if r.get("verified")),
    }

    # known_limitations
    known_limitations = [
        "dry run: verified=0 (no human review yet)",
        "Коридоры=0: 70/77 low confidence, corridor not detected",
        "Шахты=0: vents kind=vent not in rooms_final",
        "Лестница 58.76 м²: contour merged with surrounding corridors",
    ]

    # build manifest without signature
    manifest = {
        "version": version,
        "created_at": created_at,
        "user": user,
        "pdf_sha256": pdf_sha,
        "config_hash": config_hash,
        "code_version": git_rev,
        "locks": locks,
        "artifacts": artifacts,
        "counts": counts,
        "known_limitations": known_limitations,
    }

    # signature = sha256 of manifest JSON without signature field
    manifest_json = json.dumps(manifest, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    signature = sha256_text(manifest_json)
    manifest["signature"] = signature

    # write MANIFEST.json
    manifest_path = RELEASE / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))

    # write MANIFEST.sha256 (sha256 of the MANIFEST.json file itself)
    sha_path = RELEASE / "MANIFEST.sha256"
    sha_path.write_text(f"{sha256_file(manifest_path)}  MANIFEST.json\n")

    # copy artifacts to release/
    for name, path in artifact_files.items():
        if path.is_file():
            (RELEASE / name).write_bytes(path.read_bytes())

    print(f"Created {manifest_path}")
    print(f"Created {sha_path}")
    return 0


if __name__ == "__main__":
    sys.exit(run())