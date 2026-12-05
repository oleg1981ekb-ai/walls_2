"""Общие функции проекта. Папка проекта задаётся переменной ROOMS_PROJECT (по умолчанию рядом со скриптами)."""
import datetime
import json
import os
import pathlib

import yaml

ROOT = pathlib.Path(os.environ.get("ROOMS_PROJECT", pathlib.Path(__file__).resolve().parent))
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
    json.dump(obj, open(OUT / name, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def journal(event, **kw):
    """Журнал решений: каждая правка модели записывается сюда и не стирается."""
    rec = dict(ts=datetime.datetime.now().isoformat(timespec="seconds"), event=event, **kw)
    with open(OUT / "journal.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def mm_per_pt(c=None):
    return (c or cfg())["sheet"]["mm_per_pt"]
