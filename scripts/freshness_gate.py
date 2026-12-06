#!/usr/bin/env python3
"""Freshness gate: validates state before /resume and /ship entry.

Checks:
  (1) git status --porcelain=v1 --untracked-files=all is clean
  (2) tree fingerprint + state-relevant gitignored fingerprints match
  (3) policy: read-only scan + category-tagged allowlist; git add -A forbidden
  (4) optional model_id comparison: warns if model changed, exits 0

Exit codes: 0=ok (may warn), 1=dirty, 2=fingerprint mismatch, 3=policy violation.
"""

import fnmatch
import hashlib
import subprocess
import sys
from pathlib import Path


def g(*args):
    return subprocess.run(["git", *args], check=False, capture_output=True, text=True)


# Regen out/* paths that live in .gitignore (regenerated, not tracked).
REGEN_OUT_PATTERNS = [
    "out/stage_*/events.jsonl",
    "out/stage_*/state.json",
    "out/page.png",
    "out/walls_v0.*",
    "out/dimcheck.json",
    "out/flags.json",
]


def is_regen_out_path(path: str) -> bool:
    return any(fnmatch.fnmatch(path, p) for p in REGEN_OUT_PATTERNS)


def sha1(text: str) -> str:
    return hashlib.sha256(text.encode(), usedforsecurity=False).hexdigest()


def main():
    # --- parse optional --model ---
    model_id_arg = None
    args = sys.argv[1:]
    if "--model" in args:
        idx = args.index("--model")
        if idx + 1 < len(args):
            model_id_arg = args[idx + 1]

    # --- (1) git status --porcelain=v1 --untracked-files=all ---
    out = g("status", "--porcelain=v1", "--untracked-files=all")
    raw_lines = out.stdout.splitlines()

    def _clean_path(p: str) -> str:
        p = p.strip()
        if len(p) >= 2 and p[0] == '"' and p[-1] == '"':
            p = p[1:-1]
        return p

    def _is_regen(line: str) -> bool:
        parts = line.split(maxsplit=1)
        if len(parts) < 2:
            return False
        path = _clean_path(parts[1])
        return any(fnmatch.fnmatch(path, p) for p in REGEN_OUT_PATTERNS)

    dirty = [ln for ln in raw_lines if ln.strip() and not _is_regen(ln)]
    if dirty:
        print("[FAIL] Dirty working tree: uncommitted changes in tracked files")
        print("[INFO] unfiltered:", "\n".join(raw_lines))
        sys.exit(1)

    # --- (2) tree fingerprint + state-relevant gitignored fingerprints ---
    head = g("rev-parse", "HEAD")
    diff_out = g("diff", "HEAD")
    diff_text = diff_out.stdout if diff_out.returncode == 0 else ""
    tree_hash = sha1(head.stdout + diff_text)

    ac = Path(".kilo/activeContext.md")
    saved_tree = None
    saved_mem = None
    saved_model = None
    if ac.is_file():
        for line in ac.read_text().splitlines():
            lhs, _, rhs = line.partition(":")
            lhs = lhs.strip()
            rhs = rhs.strip()
            if lhs == "tree_fingerprint":
                saved_tree = rhs
            elif lhs == "memory_json_hash":
                saved_mem = rhs
            elif lhs == "model_id":
                saved_model = rhs

    # If there's a saved model and it differs from arg: warn but don't block
    if saved_model is not None and model_id_arg is not None and saved_model != model_id_arg:
        print(f"[WARN] Model changed since handoff: was '{saved_model}', now '{model_id_arg}'")

    if saved_tree is None:
        print("[FAIL] No saved tree_fingerprint in .kilo/activeContext.md")
        sys.exit(2)
    if tree_hash != saved_tree:
        print(f"[FAIL] Tree fingerprint mismatch: saved={saved_tree}, current={tree_hash}")
        sys.exit(2)

    mem_path = Path(".kilo/memory.json")
    if mem_path.is_file():
        mem_hash = sha1(mem_path.read_text())
        if saved_mem is not None and mem_hash != saved_mem:
            print(f"[FAIL] .kilo/memory.json hash mismatch: saved={saved_mem}, current={mem_hash}")
            sys.exit(2)

    # --- (3) policy: read-only scan + category-tagged allowlist ---
    st = g("status", "--porcelain", "--ignored=matching")
    allowlist_prefixes = [
        ".kilo/memory.json",
        "work/",
        "output/",
        "out/",
        ".env",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".kilo/agent-ignore.txt",
    ]
    agent_ignore = Path(".kilo/agent-ignore.txt")
    if agent_ignore.is_file():
        for line in agent_ignore.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                allowlist_prefixes.append(line)

    policy_fail = False
    unexpected = []
    for line in st.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        _status, path = parts[0], _clean_path(parts[1])
        allowed = False
        for prefix in allowlist_prefixes:
            if path == prefix or path.startswith(prefix):
                allowed = True
                break
        if not allowed:
            unexpected.append(path)
            policy_fail = True

    if policy_fail:
        items = unexpected[:10]
        print(f"[FAIL] Policy violation: unexpected gitignored files: {items}")
        sys.exit(3)

    # --- (4) model warning (already emitted) ---

    print("[OK] Freshness gate passed.")
    sys.exit(0)


if __name__ == "__main__":
    main()