"""Этап 1. Модель стен v0: пары параллельных линий стандартной толщины (ADR-002).
Результат: out/walls_v0.json и out/walls_v0.svg."""
import itertools
from collections import defaultdict

import pdfplumber

from walls_2.common import OUT, cfg, journal, jsave, mm_per_pt, pdf_path


def raw_segments(page):
    """Все отрезки листа: линии, рёбра прямоугольников, звенья незаполненных ломаных."""
    segs = [(l["x0"], l["top"], l["x1"], l["bottom"]) for l in page.lines]
    for r in page.rects:
        x0, y0, x1, y1 = r["x0"], r["top"], r["x1"], r["bottom"]
        segs += [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]
    for c in page.curves:
        if c.get("fill"):
            continue  # заливка: стрелки, точки, штриховка
        pts = c.get("pts") or []
        segs += [(a[0], a[1], b[0], b[1]) for a, b in itertools.pairwise(pts)]
    return segs


def split_orient(segs, min_len):
    v, h = [], []
    for x0, y0, x1, y1 in segs:
        if abs(x0 - x1) < 0.4 and abs(y1 - y0) >= min_len:
            v.append((round(x0, 2),) + tuple(sorted((y0, y1))))
        elif abs(y0 - y1) < 0.4 and abs(x1 - x0) >= min_len:
            h.append((round(y0, 2),) + tuple(sorted((x0, x1))))
    return sorted(set(v)), sorted(set(h))


def find_pairs(lines, w, kinds):
    """lines: (позиция, от, до). Пара = две линии на стандартном расстоянии с перекрытием.
    kinds: {толщина_мм: тип}, тип 'wall' или 'vent'. Возвращает (центр, мм, от, до, тип)."""
    k = 1.0 / mm_per_pt()
    tol, min_ov = w["tolerance_pt"], w["min_overlap_pt"]
    max_d = max(kinds) * k + tol
    out = []
    for i, a in enumerate(lines):
        for b in lines[i + 1:]:
            d = b[0] - a[0]
            if d > max_d:
                break
            ov0, ov1 = max(a[1], b[1]), min(a[2], b[2])
            for mm, kind in kinds.items():
                need = min_ov
                if mm == 400:  # колонна 400x400 или выносные линии: стена только если длиннее колонны
                    need = max(min_ov, w["column_pair_400_overlap_factor"] * mm * k)
                if abs(d - mm * k) < tol and ov1 - ov0 >= need:
                    out.append(((a[0] + b[0]) / 2, mm, ov0, ov1, kind))
    return out


def merge_pairs(pairs, pos_tol=1.5):
    """Склеиваем куски одной стены (близкий центр и толщина) в сплошные интервалы."""
    groups = defaultdict(list)
    for c, mm, a, b, kind in pairs:
        groups[(round(c / pos_tol), mm, kind)].append((c, a, b))
    segs = []
    for (_, mm, kind), items in groups.items():
        items.sort(key=lambda t: t[1])
        c = sum(t[0] for t in items) / len(items)
        cur = [items[0][1], items[0][2]]
        for _, a, b in items[1:]:
            if a <= cur[1] + 1.0:
                cur[1] = max(cur[1], b)
            else:
                segs.append((c, mm, cur[0], cur[1], kind))
                cur = [a, b]
        segs.append((c, mm, cur[0], cur[1], kind))
    return segs


def build_walls():
    c = cfg()
    w = c["walls"]
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    v, h = split_orient(raw_segments(page), w["min_len_pt"])
    v = [l for l in v if x0 <= l[0] <= x1]
    h = [l for l in h if y0 <= l[0] <= y1]
    kinds = {mm: "wall" for mm in w["standard_thickness_mm"]}
    for mm in c["contours"]["extra_thickness_mm"]:
        kinds[mm] = "vent"          # вентблок: нужен для контуров, не для проверки стен
    walls = []
    for orient, lines in (("v", v), ("h", h)):
        for n, (cc, mm, a, b, kind) in enumerate(merge_pairs(find_pairs(lines, w, kinds))):
            walls.append({"id": f"{orient.upper()}{n:04d}", "orient": orient, "c": round(cc, 2), "mm": mm,
                              "a": round(a, 2), "b": round(b, 2), "kind": kind, "src": "auto"})
    return walls


def write_svg(walls, name="walls_v0.svg", bg_png=None):
    c = cfg()
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    k = mm_per_pt(c)
    col = {100: "#1f77b4", 120: "#17becf", 180: "#2ca02c", 200: "#d62728", 400: "#9467bd", 360: "#ff7f0e"}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {x1 - x0} {y1 - y0}">']
    if bg_png:
        parts.append(f'<image href="{bg_png}" x="0" y="0" width="{c["sheet"].get("page_width_pt", 2526)}" opacity="0.35"/>')
    for wl in walls:
        half = wl["mm"] / k / 2
        if wl["orient"] == "v":
            r = (wl["c"] - half, wl["a"], 2 * half, wl["b"] - wl["a"])
        else:
            r = (wl["a"], wl["c"] - half, wl["b"] - wl["a"], 2 * half)
        parts.append(f'<rect x="{r[0]:.2f}" y="{r[1]:.2f}" width="{r[2]:.2f}" height="{r[3]:.2f}" '
                     f'fill="{col.get(wl["mm"], "#444")}" fill-opacity="0.55"><title>{wl["id"]} {wl["mm"]} мм</title></rect>')
    parts.append("</svg>")
    (OUT / name).write_text("\n".join(parts), encoding="utf-8")


def run():
    walls = build_walls()
    jsave("walls_v0.json", walls)
    write_svg(walls)
    n = {k: sum(1 for w in walls if w["mm"] == k) for k in sorted({w["mm"] for w in walls})}
    journal("walls_v0_built", count=len(walls), by_thickness=n, is_decision=False)
    print(f"Этап 1: стен {len(walls)}, по толщине (мм): {n}")


if __name__ == "__main__":
    run()
