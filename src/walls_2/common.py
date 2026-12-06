"""Общие функции проекта. Папка проекта задаётся переменной ROOMS_PROJECT (по умолчанию — корень проекта с pyproject.toml)."""
import datetime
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


def journal(event, stage=0, file="decisions.jsonl", **kw):
    """Журнал решений: каждая правка модели записывается сюда и не стирается."""
    rec = dict(ts=datetime.datetime.now().isoformat(timespec="seconds"), event=event, **kw)
    stage_dir = OUT / f"stage_{stage}"
    stage_dir.mkdir(parents=True, exist_ok=True)
    with open(stage_dir / file, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def mm_per_pt(c=None):
    return (c or cfg())["sheet"]["mm_per_pt"]
