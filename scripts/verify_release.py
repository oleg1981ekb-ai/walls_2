#!/usr/bin/env python3
"""Verify release MANIFEST in out/release/.

R1. MANIFEST.json exists, valid JSON
R2. signature == sha256(JSON without signature field)
R3. pdf_sha256 == sha256(input/sheet.pdf)
R4. config_hash == sha256(project.yaml canonical)
R5. code_version == git rev-parse HEAD
R6. each artifact: sha256(file) == MANIFEST.artifacts[file]
R7. each LOCK: sha256(LOCK) == MANIFEST.locks[stage]
R8. MANIFEST.sha256 == sha256(MANIFEST.json)

Exit 0 if all PASS, 1 if any FAIL.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DIR = ROOT / "out" / "release"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def canonical_yaml(path: Path) -> str:
    import yaml
    data = yaml.safe_load(path.read_text())
    return yaml.dump(data, sort_keys=True, allow_unicode=True)


def verify(release_dir: Path = DEFAULT_DIR) -> int:
    results = []
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        results.append(f"  {name}: {'PASS' if cond else 'FAIL'}" + (f" ({detail})" if detail else ""))
        if not cond:
            ok = False

    manifest_path = release_dir / "MANIFEST.json"
    sha_path = release_dir / "MANIFEST.sha256"

    # R1: MANIFEST.json exists, valid JSON
    try:
        manifest = json.loads(manifest_path.read_text())
        check("R1", True)
    except (OSError, json.JSONDecodeError) as e:
        check("R1", False, str(e))
        print("\n".join(results))
        print("RESULT: FAIL")
        return 1

    # R2: signature
    manifest_copy = dict(manifest)
    sig = manifest_copy.pop("signature", None)
    manifest_json = json.dumps(manifest_copy, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    computed_sig = sha256_text(manifest_json)
    check("R2", sig is not None and sig == computed_sig, f"expected={computed_sig[:12]} got={str(sig)[:12]}")

    # R3: pdf_sha256
    pdf_path = ROOT / "input" / "sheet.pdf"
    if pdf_path.is_file():
        expected_pdf = sha256_file(pdf_path)
        check("R3", manifest.get("pdf_sha256") == expected_pdf)
    else:
        check("R3", True, "SKIP (no input/sheet.pdf)")

    # R4: config_hash
    cfg_path = ROOT / "project.yaml"
    if cfg_path.is_file():
        expected_cfg = sha256_text(canonical_yaml(cfg_path))
        check("R4", manifest.get("config_hash") == expected_cfg)
    else:
        check("R4", True, "SKIP (no project.yaml)")

    # R5: code_version
    git_rev = subprocess.run(["git", "rev-parse", "HEAD"], check=False, capture_output=True, text=True, cwd=ROOT).stdout.strip()
    check("R5", manifest.get("code_version") == git_rev)

    # R6: artifacts
    artifacts = manifest.get("artifacts", {})
    for name, expected_hash in artifacts.items():
        art_path = release_dir / name
        if art_path.is_file():
            actual = sha256_file(art_path)
            check(f"R6:{name}", actual == expected_hash)
        else:
            check(f"R6:{name}", False, "MISSING")

    # R7: locks
    locks = manifest.get("locks", {})
    for stage, expected_lock_hash in locks.items():
        lock_path = ROOT / "out" / stage / "LOCK"
        if lock_path.is_file():
            actual = sha256_file(lock_path)
            check(f"R7:{stage}", actual == expected_lock_hash)
        else:
            check(f"R7:{stage}", False, "MISSING")

    # R8: MANIFEST.sha256
    try:
        sha_content = sha_path.read_text().split()[0]
        actual_sha = sha256_file(manifest_path)
        check("R8", sha_content == actual_sha)
    except OSError as e:
        check("R8", False, str(e))

    print("\n".join(results))
    print(f"RESULT: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    target = DEFAULT_DIR
    args = sys.argv[1:]
    if args:
        target = Path(args[0])
    sys.exit(verify(target))