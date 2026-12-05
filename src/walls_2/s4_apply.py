"""Этап 4-5. Применение решений по стенам и фиксация модели v1.0.
Решения берутся из файла walls_review_decisions.json (его скачивает страница проверки) и из wall_decisions.yaml
(ручные правки: добавить стену, изменить толщину). Все правки пишутся в журнал.
Фиксация v1.0 запрещена, пока есть флаги высокого приоритета без решения (флаг --force отменяет запрет)."""
import json
import sys

import yaml

from walls_2.common import ROOT, jload, journal, jsave
from walls_2.s1_walls import write_svg


def run(freeze=False, force=False):
    walls = {w["id"]: w for w in jload("walls_v0.json")}
    flags = {f["id"]: f for f in jload("flags.json")}
    dec_path = ROOT / "walls_review_decisions.json"
    decisions = json.load(open(dec_path, encoding="utf-8")) if dec_path.exists() else {}
    manual_path = ROOT / "wall_decisions.yaml"
    manual = yaml.safe_load(open(manual_path, encoding="utf-8")) if manual_path.exists() else {}
    manual = manual or {}
    # ручные правки: remove: [id], thickness: {id: мм}, add: [{orient, c, mm, a, b}]
    for wid in manual.get("remove", []):
        if walls.pop(wid, None):
            journal("wall_removed", wall=wid)
    for wid, mm in (manual.get("thickness") or {}).items():
        if wid in walls:
            walls[wid]["mm"] = mm
            journal("wall_thickness", wall=wid, mm=mm)
    for n, w in enumerate(manual.get("add", []), 1):
        wid = f"M{n:04d}"
        walls[wid] = dict(id=wid, kind="wall", src="manual", **w)
        journal("wall_added", wall=wid, **w)
    for fid, act in decisions.items():
        journal("flag_decision", flag=fid, action=act)
    open_flags = [f["id"] for f in flags.values() if f["priority"] <= 2 and f["id"] not in decisions]
    out = list(walls.values())
    jsave("walls_current.json", out)
    write_svg(out, "walls_current.svg")
    print(f"Этап 4: стен {len(out)}, решений по флагам {len(decisions)}, открытых флагов высокого приоритета {len(open_flags)}")
    if freeze:
        if open_flags and not force:
            print("Фиксация v1.0 отклонена: есть флаги без решения. Закройте их или запустите с --force.")
            return False
        jsave("walls_v1.0.json", out)
        write_svg(out, "walls_v1.0.svg")
        journal("walls_frozen", version="1.0", count=len(out), forced=bool(open_flags))
        print("Модель стен v1.0 зафиксирована: out/walls_v1.0.json")
    return True


if __name__ == "__main__":
    run(freeze="--freeze" in sys.argv, force="--force" in sys.argv)
