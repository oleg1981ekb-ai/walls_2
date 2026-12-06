"""Общие функции проекта. Папка проекта задаётся переменной ROOMS_PROJECT (по умолчанию — корень проекта с pyproject.toml)."""
import datetime
import hashlib
import json
import os
import pathlib

import yaml


def _find_project_root() -> pathlib.Path:
    """Корень проекта = ближайший предок с pyproject.toml; fallback — папка модуля."""
    p = pathlib.Path(__file__).resolve()
    for parent in [p.parent, *p.parents]:
        if (parent / "pyproject.toml").is_file():
            return parent
    return p.parent


ROOT = pathlib.Path(os.environ.get("ROOMS_PROJECT", _find_project_root()))
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)


def cfg():
    return yaml.safe_load(open(ROOT / "project.yaml", encoding="utf-8"))


def pdf_path(c=None):
    c = c or cfg()
    p = pathlib.Path(c["sheet"]["pdf"])
    return p if p.is_absolute() else ROOT / p


def jload(name):
    return json.load(open(OUT / name, encoding="utf-8"))


def jsave(name, obj):
    with open(OUT / name, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def _sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def journal(event, stage=0, is_decision=False, **kw):
    """Журнал: is_decision=True → out/stage_<n>/decisions.jsonl (с цепочкой prev);
    is_decision=False → out/stage_<n>/events.jsonl (системные события, без цепочки)."""
    rec = dict(ts=datetime.datetime.now().isoformat(timespec="seconds"), event=event, **kw)
    stage_dir = OUT / f"stage_{stage}"
    stage_dir.mkdir(parents=True, exist_ok=True)
    if is_decision:
        path = stage_dir / "decisions.jsonl"
        prev = None
        if path.exists():
            lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if lines:
                prev = _sha256_text(lines[-1])
        rec["prev"] = prev
    else:
        path = stage_dir / "events.jsonl"
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def mm_per_pt(c=None):
    return (c or cfg())["sheet"]["mm_per_pt"]
