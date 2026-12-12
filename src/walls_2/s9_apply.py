"""Этап 9. Применение решений по помещениям: тип, объединение, исключение.
Источники: types_*_decisions.json (скачивает страница 8б) и rooms_decisions.yaml (ручные правки):
  type: {R012: Санузел}   merge: [[R010, R011]]   exclude: [R020]
Результат: out/rooms_final.json. Помещения с невыбранным решением помечаются как неподтверждённые."""
import glob
import json

import yaml

from walls_2.common import ROOT, jload, journal, jsave


def run():
    rooms = {r["id"]: r for r in jload("rooms_typed.json")}
    status = {}
    for f in glob.glob(str(ROOT / "types_*_decisions.json")):
        for rid, act in json.load(open(f, encoding="utf-8")).items():
            status[rid] = act
            journal("room_decision", stage=6, room=rid, action=act)
    p = ROOT / "rooms_decisions.yaml"
    man = (yaml.safe_load(open(p, encoding="utf-8")) if p.exists() else None) or {}
    for rid, t in (man.get("type") or {}).items():
        if rid in rooms:
            rooms[rid]["type"], rooms[rid]["confidence"] = t, "подтверждено вручную"
            journal("room_type", stage=6, room=rid, type=t)
    for a, b in man.get("merge") or []:
        if a in rooms and b in rooms:
            ra, rb = rooms[a], rooms.pop(b)
            ra["polygon"] += rb["polygon"]
            ra["area_m2"] = round(ra["area_m2"] + rb["area_m2"], 2)
            ra["merged_with"] = ra.get("merged_with", []) + [b]
            journal("room_merge", stage=6, a=a, b=b)
    for rid in man.get("exclude") or []:
        if rooms.pop(rid, None):
            journal("room_excluded", stage=6, room=rid)
    final = []
    for r in rooms.values():
        if r["type"] == "обломок" or status.get(r["id"]) == "не считать":
            continue
        r["verified"] = status.get(r["id"]) == "верно" or r["confidence"] == "подтверждено вручную"
        final.append(r)
    final.sort(key=lambda r: (round(r["pole"][1] / 70), r["pole"][0]))      # ряды сверху вниз, внутри ряда слева направо
    for n, r in enumerate(final, 1):
        r["no"] = n
    jsave("rooms_final.json", final)
    ver = sum(1 for r in final if r["verified"])
    nvent = sum(1 for r in final if r.get("src") == "vent_grid")
    print(f"Этап 9: помещений {len(final)} (вентканалов {nvent}), подтверждено человеком {ver}, "
          f"не подтверждено {len(final) - ver}")


if __name__ == "__main__":
    run()
