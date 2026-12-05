"""Этап 3. Флаги подозрительных мест + карточки для проверки (этап 4).
Флаги: несошедшиеся размеры, засечки без стены, зазоры в стыках стен, короткие обрывки стен.
Результат: out/flags.json и out/walls_review.html."""
import itertools

from walls_2 import review
from walls_2.common import cfg, jload, journal, jsave, mm_per_pt

PRIORITY = {"dim_no_wall": 1, "junction_gap": 2, "short_wall": 3}


def _geom_dim_no_wall(x, y, span_mm, end_idx):
    return {"point": [round(x, 1), round(y, 1)], "span_mm": span_mm, "end_idx": end_idx}


def _geom_junction_gap(p, q, gap_mm):
    return {
        "p": {"orient": p["orient"], "c": round(p["c"], 2), "mm": p["mm"], "a": round(p["a"], 2), "b": round(p["b"], 2)},
        "q": {"orient": q["orient"], "c": round(q["c"], 2), "mm": q["mm"], "a": round(q["a"], 2), "b": round(q["b"], 2)},
        "gap_mm": gap_mm,
    }


def _geom_short_wall(w):
    return {
        "orient": w["orient"], "c": round(w["c"], 2), "mm": w["mm"], "a": round(w["a"], 2), "b": round(w["b"], 2)
    }


def run(make_cards=True, limit=150, include_short=False):
    c = cfg()
    k = mm_per_pt(c)
    fl = c["flags"]
    walls = [w for w in jload("walls_v0.json") if w["kind"] == "wall"]
    flags = []
    # 1) засечки размеров, у которых нет стены в модели
    for r in jload("dimcheck.json"):
        if r["status"] == "стена не найдена":
            i = 0 if r["ends"][0] is False else 1
            x, y = (r["t"][i], r["line"]) if r["orient"] == "h" else (r["line"], r["t"][i])
            flags.append({
                "type": "dim_no_wall",
                "x": x, "y": y,
                "text": f"Размер {r['span_mm']} мм: у засечки нет стены в модели",
                "stage": 3, "schema": 1, "user": "",
                "wall_ids": [],
                "geom": _geom_dim_no_wall(x, y, r["span_mm"], i),
            })
    # 2) зазоры между концами стен на одной оси (неплотные стыки)
    by_axis = {}
    for w in walls:
        by_axis.setdefault((w["orient"], round(w["c"] / 2.0)), []).append(w)
    for (o, _), items in by_axis.items():
        items.sort(key=lambda w: w["a"])
        for p, q in itertools.pairwise(items):
            gap = (q["a"] - p["b"]) * k
            if 0 < gap <= fl["junction_gap_max_mm"]:
                mid = (p["b"] + q["a"]) / 2
                x, y = (p["c"], mid) if o == "v" else (mid, p["c"])
                flags.append({
                    "type": "junction_gap",
                    "x": x, "y": y,
                    "text": f"Зазор {gap:.0f} мм между концами стен",
                    "stage": 3, "schema": 1, "user": "",
                    "wall_ids": [p["id"], q["id"]],
                    "geom": _geom_junction_gap(p, q, int(gap)),
                })
    # 3) короткие обрывы: возможно, не стена
    for w in walls:
        if (w["b"] - w["a"]) * k < fl["short_wall_max_mm"] and w["mm"] != 400:
            mid = (w["a"] + w["b"]) / 2
            x, y = (w["c"], mid) if w["orient"] == "v" else (mid, w["c"])
            flags.append({
                "type": "short_wall",
                "x": x, "y": y,
                "text": f"Короткий участок {(w['b'] - w['a']) * k:.0f} мм, толщина {w['mm']} мм",
                "stage": 3, "schema": 1, "user": "",
                "wall_ids": [w["id"]],
                "geom": _geom_short_wall(w),
            })
    for n, f in enumerate(sorted(flags, key=lambda f: PRIORITY[f["type"]]), 1):
        f["id"] = f"F{n:04d}"
        f["priority"] = PRIORITY[f["type"]]
        f["x"], f["y"] = round(f["x"], 1), round(f["y"], 1)
    flags = sorted(flags, key=lambda f: f["id"])
    jsave("flags.json", flags)
    cnt = {}
    for f in flags:
        cnt[f["type"]] = cnt.get(f["type"], 0) + 1
    journal("flags_built", total=len(flags), **cnt)
    print(f"Этап 3: флагов {len(flags)}: {cnt}")
    if make_cards:
        png, sc = review.render_page(200)
        items = []
        shown = [f for f in flags if include_short or f["priority"] <= 2][:limit]
        for f in shown:
            review.crop(png, sc, f["x"], f["y"], fl["crop_half_pt"], f"crop_{f['id']}.png")
            items.append({"id": f["id"], "title": f["type"], "text": f["text"], "img": f"crop_{f['id']}.png"})
        review.build_page("walls_review", "Проверка стен: подозрительные места", items,
                          ["стена верна", "это не стена", "нужно добавить стену", "изменить толщину"])
        print(f"  карточек: {len(items)} из {len(flags)} (out/walls_review.html); короткие обрывки в карточки не входят")


if __name__ == "__main__":
    import sys
    run(include_short="--all" in sys.argv)