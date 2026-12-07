"""Этап 6. Проёмы: разрывы между концами стен на одной оси + отметки (цифра в кружке) + ведомость проёмов.
Для каждого разрыва ищем ближайшую отметку, сверяем ширину с маркой по ведомости (project.yaml: openings.schedule_mm).
Результат: out/openings.json со статусом каждого проёма."""
import itertools
import re
from collections import defaultdict

import pdfplumber

from walls_2.common import cfg, jload, journal, jsave, mm_per_pt, pdf_path


def marks(page, area):
    x0, y0, x1, y1 = area
    out = []
    circles = [cv for cv in page.curves if 9 <= cv["x1"] - cv["x0"] <= 16 and 9 <= cv["bottom"] - cv["top"] <= 16]
    for w in page.extract_words():
        if re.fullmatch(r"[1-9]", w["text"]) and x0 <= w["x0"] <= x1 and y0 <= w["top"] <= y1:
            cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
            if any(abs((cv["x0"] + cv["x1"]) / 2 - cx) < 3 and abs((cv["top"] + cv["bottom"]) / 2 - cy) < 3 for cv in circles):
                out.append({"x": cx, "y": cy, "mark": int(w["text"])})
    return out


def run(walls_file="walls_v1.0.json"):
    c = cfg()
    o = c["openings"]
    k = mm_per_pt(c)
    page = pdfplumber.open(pdf_path(c)).pages[0]
    mk = marks(page, c["sheet"]["plan_area_pt"])
    sched = {int(m): w for m, w in o["schedule_mm"].items()}
    walls = [w for w in jload(walls_file) if w["kind"] == "wall"]
    by_axis = defaultdict(list)
    for w in walls:
        by_axis[(w["orient"], round(w["c"] / 2.0))].append(w)
    res = []
    for (orient, _), items in by_axis.items():
        items.sort(key=lambda w: w["a"])
        for p, q in itertools.pairwise(items):
            gap = (q["a"] - p["b"]) * k
            if not (o["gap_min_mm"] <= gap <= o["gap_max_mm"]):
                continue
            mid = (p["b"] + q["a"]) / 2
            x, y = (p["c"], mid) if orient == "v" else (mid, p["c"])
            near = sorted(((m["x"] - x) ** 2 + (m["y"] - y) ** 2, m) for m in mk)
            m = near[0][1] if near and near[0][0] <= o["mark_radius_pt"] ** 2 else None
            item = {"orient": orient, "x": round(x, 1), "y": round(y, 1), "gap_mm": round(gap)}
            if m:
                width = sched.get(m["mark"])
                item["mark"] = m["mark"]
                ok = width is not None and abs(gap - width) <= 60
                item["status"] = "подтверждён" if ok else "ширина не совпала с маркой"
                item["passage"] = False
            elif gap <= o["standard_door_max_mm"]:
                item["status"] = "дверь без отметки"
                item["passage"] = False
            else:
                item["status"] = "широкий разрыв без отметки"      # возможно, открытый проход, не дверь
                item["passage"] = True
            res.append(item)
    for n, r in enumerate(res, 1):
        r["id"] = f"O{n:04d}"
    jsave("openings.json", res)
    cnt = {}
    for r in res:
        cnt[r["status"]] = cnt.get(r["status"], 0) + 1
    journal("openings", stage=3, total=len(res), marks=len(mk), **cnt, passage=cnt.get("широкий разрыв без отметки", 0))
    print(f"Этап 6: отметок {len(mk)}, проёмов-разрывов {len(res)}: {cnt} passage={cnt.get('широкий разрыв без отметки', 0)}")


if __name__ == "__main__":
    import sys
    run(sys.argv[1] if len(sys.argv) > 1 else "walls_v1.0.json")
