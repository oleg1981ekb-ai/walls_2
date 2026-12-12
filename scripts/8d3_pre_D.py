"""TASK 8d-3-pre-D: детекция вента по РЕШЁТКЕ (толстые линии + grid) — последний авто-подход.

Гипотеза D: вент = решётка из толстых линий (linewidth >= 0.48) на границе комнаты:
2+ вертикальные + 2+ горизонтальные линии с шагом 100–400 мм и >=4 пересечениями,
в полосе 500 мм от полигона комнаты. Ищем структуру, а не заливку/пустоту.
Диагностика (pipeline s1-s11 не изменяется). Вход: input/sheet.pdf (lines),
rooms_final.json (76 комнат), rooms_typed.json (18 санузлов), out/page.png.
Выход: out/vents_review/20–23 PNG + grids_D.csv + bathrooms_audit_D.csv.

Запуск: python3 scripts/8d3_pre_D.py
"""
import csv
import itertools
import math
from collections import Counter

import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

OUT_REVIEW = OUT / "vents_review"
LW_MIN = 0.48
LEN_MIN, LEN_MAX = 50.0, 600.0        # мм
STEP_MIN, STEP_MAX = 100.0, 400.0     # мм, шаг между соседними линиями решётки
INT_MIN = 4
MATCH_MM = 500.0


def get_fonts():
    try:
        return (ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 52),
                ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 30),
                ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 26))
    except OSError:
        d = ImageFont.load_default()
        return d, d, d


def blended_bg(page_w, page_h):
    img = Image.open(OUT / "page.png").convert("RGB")
    bg = Image.blend(Image.new("RGB", img.size, (255, 255, 255)), img, 0.3)
    return bg, img.width / page_w, img.height / page_h


def pt_seg_dist(p, a, b):
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    if dx == dy == 0:
        return math.hypot(p[0] - ax, p[1] - ay)
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def seg_intersect(a, b, c, d):
    def orient(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if v == 0 else (1 if v > 0 else -1)

    def on(p, q, r):
        return min(p[0], r[0]) <= q[0] <= max(p[0], r[0]) and min(p[1], r[1]) <= q[1] <= max(p[1], r[1])

    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if o1 != o2 and o3 != o4:
        return True
    return ((o1 == 0 and on(a, c, b)) or (o2 == 0 and on(a, d, b))
            or (o3 == 0 and on(c, a, d)) or (o4 == 0 and on(c, b, d)))


def seg_seg_dist(a, b, c, d):
    if seg_intersect(a, b, c, d):
        return 0.0
    return min(pt_seg_dist(a, c, d), pt_seg_dist(b, c, d), pt_seg_dist(c, a, b), pt_seg_dist(d, a, b))


def rect_to_polygon_mm(bbox, polygon, k):
    """Расстояние (мм) от bbox до ЗАПОЛНЕННОГО полигона: 0 при пересечении/внутри."""
    bx0, by0, bx1, by1 = bbox
    # вершина полигона внутри bbox или угол bbox внутри полигона → пересечение
    def in_poly(p):
        x, y = p
        inside = False
        n = len(polygon)
        for i in range(n):
            xi, yi = polygon[i]
            xj, yj = polygon[(i + 1) % n]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
                inside = not inside
        return inside

    if any(bx0 <= vx <= bx1 and by0 <= vy <= by1 for vx, vy in polygon):
        return 0.0
    if any(in_poly(c) for c in ((bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1))):
        return 0.0
    corners = [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)]
    edges = [(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    best = 1e18
    n = len(polygon)
    for i in range(n):
        a, b = polygon[i], polygon[(i + 1) % n]
        for e0, e1 in edges:
            best = min(best, seg_seg_dist(e0, e1, a, b))
    return best * k


TOL_MM = 100.0  # допуск шагов/пересечений из формулировки «±100 мм» (Step 2)


def cluster_lines(lines, pos_key, lo_key, hi_key, k):
    """Кластер параллельных линий: цепочка по шагу <= TOL_MM между соседними
    позициями (двойные линии одной планки). Центр — медиана позиций."""
    ordered = sorted(lines, key=lambda l: l[pos_key])
    groups, cur = [], [ordered[0]] if ordered else []
    for prev, line in itertools.pairwise(ordered):
        if (line[pos_key] - prev[pos_key]) * k <= TOL_MM:
            cur.append(line)
        else:
            groups.append(cur)
            cur = [line]
    if cur:
        groups.append(cur)
    return [{"center": sorted(gg[pos_key] for gg in grp)[len(grp) // 2],
             "lines": grp,
             "lo": min(gg[lo_key] for gg in grp),
             "hi": max(gg[hi_key] for gg in grp)} for grp in groups]


def local_groups(clusters, k):
    """Локальные группы кластеров: ребра между кластерами с шагом центров
    100–400 мм и перекрывающимися (с допуском) протяжённостями."""
    parent = list(range(len(clusters)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    tol_pt = TOL_MM / k
    for i, a in enumerate(clusters):
        for j in range(i + 1, len(clusters)):
            b = clusters[j]
            step = (b["center"] - a["center"]) * k
            if step > STEP_MAX:
                break
            if step < STEP_MIN:
                continue
            if a["lo"] <= b["hi"] + tol_pt and b["lo"] <= a["hi"] + tol_pt:
                parent[find(i)] = find(j)
    comps = {}
    for idx, cl in enumerate(clusters):
        comps.setdefault(find(idx), []).append(cl)
    return [comp for comp in comps.values() if len(comp) >= 2]


def main():
    OUT_REVIEW.mkdir(parents=True, exist_ok=True)
    c = cfg()
    k = mm_per_pt(c)
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    page_w, page_h = page.width, page.height
    img_page, sx, sy = blended_bg(page_w, page_h)
    f_big, f_small, f_font = get_fonts()

    # Шаг 1: толстые линии в диапазоне длин, внутри plan_area (+margin на матчинг)
    margin = MATCH_MM / k
    thick_v, thick_h, n_thick_all = [], [], 0
    for l in page.lines:
        if (l.get("linewidth") or 0) < LW_MIN:
            continue
        n_thick_all += 1
        cx, cy = (l["x0"] + l["x1"]) / 2, (l["top"] + l["bottom"]) / 2
        if not (x0 - margin <= cx <= x1 + margin and y0 - margin <= cy <= y1 + margin):
            continue
        if abs(l["x1"] - l["x0"]) < 0.4 and LEN_MIN <= (l["bottom"] - l["top"]) * k <= LEN_MAX:
            thick_v.append(l)
        elif abs(l["bottom"] - l["top"]) < 0.4 and LEN_MIN <= (l["x1"] - l["x0"]) * k <= LEN_MAX:
            thick_h.append(l)
    print(f"thick lines (lw>=0.48) всего на листе: {n_thick_all}; в plan_area+500мм: "
          f"V={len(thick_v)} H={len(thick_h)}")

    # Шаг 2: кластеры по позиции (±100 мм) → локальные группы → пары с пересечениями
    v_clusters = cluster_lines(thick_v, "x0", "top", "bottom", k)
    h_clusters = cluster_lines(thick_h, "top", "x0", "x1", k)
    v_groups = local_groups(v_clusters, k)
    h_groups = local_groups(h_clusters, k)
    print(f"v_clusters={len(v_clusters)} h_clusters={len(h_clusters)} "
          f"v_groups={len(v_groups)} h_groups={len(h_groups)}")
    tol_pt = TOL_MM / k
    grids = []
    for vg in v_groups:
        for hg in h_groups:
            hit_v, hit_h, hit_lines_v, hit_lines_h, inter = {}, {}, set(), set(), 0
            for vc in vg:
                for hc in hg:
                    pair_lines = [(v, h) for v in vc["lines"] for h in hc["lines"]
                                  if h["x0"] - tol_pt <= v["x0"] <= h["x1"] + tol_pt
                                  and v["top"] - tol_pt <= h["top"] <= v["bottom"] + tol_pt]
                    if pair_lines:
                        inter += 1
                        hit_v[id(vc)] = vc
                        hit_h[id(hc)] = hc
                        for v, h in pair_lines:
                            hit_lines_v.add(id(v))
                            hit_lines_h.add(id(h))
            if inter < INT_MIN:
                continue
            vlines = [v for vc in hit_v.values() for v in vc["lines"] if id(v) in hit_lines_v]
            hlines = [h for hc in hit_h.values() for h in hc["lines"] if id(h) in hit_lines_h]
            grids.append({
                "bbox": [round(min([v["x0"] for v in vlines] + [h["x0"] for h in hlines]), 1),
                         round(min([v["top"] for v in vlines] + [h["top"] for h in hlines]), 1),
                         round(max([v["x0"] for v in vlines] + [h["x1"] for h in hlines]), 1),
                         round(max([v["bottom"] for v in vlines] + [h["bottom"] for h in hlines]), 1)],
                "v_count": len(hit_v), "h_count": len(hit_h), "intersections": inter,
                "_v": vlines, "_h": hlines,
                "_v_centers": sorted(vc["center"] for vc in hit_v.values()),
                "_h_centers": sorted(hc["center"] for hc in hit_h.values()),
            })
    grids.sort(key=lambda g: (-g["intersections"], g["bbox"]))
    for i, g in enumerate(grids, 1):
        g["id"] = f"G-{i:02d}"
    dist_inter = Counter(min(g["intersections"], 8) for g in grids)
    print(f"grids_total={len(grids)} intersections(4/6/8+): "
          f"{dist_inter.get(4, 0)}/{dist_inter.get(6, 0)}/{sum(v for kk, v in dist_inter.items() if kk >= 8)}")

    # Шаг 3: matching grid → ближайшая комната (rooms_final)
    rooms = jload("rooms_final.json")
    for g in grids:
        dists = [(rect_to_polygon_mm(g["bbox"], r["polygon"], k), r["id"], r["type"]) for r in rooms]
        d, rid, rtype = min(dists)
        g["distance_mm"] = round(d)
        g["matched_room_id"] = rid if d < MATCH_MM else ""
        g["matched_room_type"] = rtype if d < MATCH_MM else ""
        baths_d = {b["id"]: rect_to_polygon_mm(g["bbox"], b["polygon"], k)
                   for b in jload("rooms_typed.json") if b["type"] == "Санузел"}
        g["_bath_dists"] = {bid: round(dd) for bid, dd in baths_d.items()}
    type_dist = Counter(g["matched_room_type"] or "other" for g in grids)
    print("matched_room_types:", dict(type_dist))

    # Шаг 4: sanity по 18 санузлам
    baths = [r for r in jload("rooms_typed.json") if r["type"] == "Санузел"]
    audit = []
    for b in baths:
        near = [g for g in grids if g["_bath_dists"][b["id"]] < MATCH_MM]
        n = len(near)
        status = "OVER" if n >= 3 else ("OK" if n >= 1 else "MISSING")
        audit.append({"sanitary_id": b["id"], "area_m2": b["area_m2"], "n_grids_nearby": n,
                      "has_vent": bool(near), "status": status,
                      "grid_ids": ",".join(g["id"] for g in near), "_room": b})
    n_ok = sum(1 for a in audit if a["status"] == "OK")
    n_has = sum(1 for a in audit if a["has_vent"])
    missing = [a for a in audit if a["status"] == "MISSING"]
    over = [a for a in audit if a["status"] == "OVER"]
    print(f"bathrooms: has_vent={n_has} OK={n_ok} MISSING={len(missing)} "
          f"{[a['sanitary_id'] for a in missing]} OVER={len(over)} "
          f"{[(a['sanitary_id'], a['n_grids_nearby']) for a in over]}")

    # Шаг 5: визуализация
    colors = {"OK": (0, 170, 0), "MISSING": (220, 30, 30), "OVER": (230, 180, 0)}

    def bath_overlay(subset):
        ov = Image.new("RGBA", img_page.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        for a in subset:
            col = colors[a["status"]]
            dr.polygon([(pxx * sx, pyy * sy) for pxx, pyy in a["_room"]["polygon"]],
                       fill=col + (70,), outline=col + (255,), width=4)
        return ov

    def draw_grids(dr, subset, labels=False):
        for g in subset:
            bx0, by0, bx1, by1 = g["bbox"]
            dr.rectangle([bx0 * sx, by0 * sy, bx1 * sx, by1 * sy], outline=(255, 0, 0), width=4)
            if labels:
                dr.text((bx0 * sx + 4, by0 * sy - 34), g["id"], fill=(255, 0, 0), font=f_small)

    # 20: все grid на плане
    img = img_page.copy()
    dr = ImageDraw.Draw(img)
    for r in rooms:
        col = (0, 160, 0) if r["type"] == "Санузел" else (170, 170, 170)
        dr.polygon([(pxx * sx, pyy * sy) for pxx, pyy in r["polygon"]], outline=col, width=2)
    draw_grids(dr, grids, labels=True)
    dr.text((20, 20), f"20 grids on plan (n={len(grids)}): красные bbox, зелёный=санузлы",
            fill=(255, 0, 0), font=f_big)
    img.save(OUT_REVIEW / "20_grid_all_plan.png")

    # 21: zoom 5 санузлов (сначала с grid, добиваем MISSING)
    full = Image.open(OUT / "page.png").convert("RGB")
    chosen = [a for a in audit if a["has_vent"]][:3] + [a for a in audit if not a["has_vent"]][:2]
    tiles = []
    for a in chosen:
        bx0, by0, bx1, by1 = a["_room"]["bbox"]
        pad = 60
        cx0, cy0 = max(bx0 - pad, 0), max(by0 - pad, 0)
        crop = full.crop((round(cx0 * sx), round(cy0 * sy),
                          round(min(bx1 + pad, page_w) * sx), round(min(by1 + pad, page_h) * sy)))
        d2 = ImageDraw.Draw(crop)
        d2.polygon([((pxx - cx0) * sx, (pyy - cy0) * sy) for pxx, pyy in a["_room"]["polygon"]],
                   outline=colors[a["status"]], width=5)
        for g in grids:
            if g["_bath_dists"][a["sanitary_id"]] < MATCH_MM:
                for v in g["_v"]:
                    d2.line([((v["x0"] - cx0) * sx, (v["top"] - cy0) * sy),
                             ((v["x0"] - cx0) * sx, (v["bottom"] - cy0) * sy)], fill=(255, 0, 0), width=4)
                for h in g["_h"]:
                    d2.line([((h["x0"] - cx0) * sx, (h["top"] - cy0) * sy),
                             ((h["x1"] - cx0) * sx, (h["top"] - cy0) * sy)], fill=(255, 0, 0), width=4)
        title = f"{a['sanitary_id']} {a['status']} grids={a['n_grids_nearby']}"
        tile = Image.new("RGB", (crop.width, crop.height + 44), (255, 255, 255))
        tile.paste(crop, (0, 44))
        ImageDraw.Draw(tile).text((8, 6), title, fill=(255, 0, 0), font=f_font)
        tiles.append(tile)
    if tiles:
        W = max(t.width for t in tiles)
        zoom = Image.new("RGB", (W, sum(t.height for t in tiles)), (255, 255, 255))
        yy = 0
        for t in tiles:
            zoom.paste(t, (0, yy))
            yy += t.height
        zoom.save(OUT_REVIEW / "21_grid_zoom_5.png")

    # 22: только MISSING
    img = img_page.copy()
    img.paste(Image.alpha_composite(img.convert("RGBA"), bath_overlay(missing)).convert("RGB"), (0, 0))
    dr = ImageDraw.Draw(img)
    for a in missing:
        cx, cy = a["_room"]["pole"][0] * sx, a["_room"]["pole"][1] * sy
        dr.text((cx - 30, cy - 16), a["sanitary_id"], fill=(220, 30, 30), font=f_small)
    dr.text((20, 20), f"22 MISSING (D) (n={len(missing)})", fill=(220, 30, 30), font=f_big)
    img.save(OUT_REVIEW / "22_grid_missing_D.png")

    # 23: один пример grid крупно (макс. пересечений), линии+подписи
    if grids:
        g = grids[0]
        bx0, by0, bx1, by1 = g["bbox"]
        pad = 50
        cx0, cy0 = max(bx0 - pad, 0), max(by0 - pad, 0)
        crop = full.crop((round(cx0 * sx), round(cy0 * sy),
                          round(min(bx1 + pad, page_w) * sx), round(min(by1 + pad, page_h) * sy)))
        d2 = ImageDraw.Draw(crop)
        for v in g["_v"]:
            d2.line([((v["x0"] - cx0) * sx, (v["top"] - cy0) * sy),
                     ((v["x0"] - cx0) * sx, (v["bottom"] - cy0) * sy)], fill=(255, 0, 0), width=5)
        for h in g["_h"]:
            d2.line([((h["x0"] - cx0) * sx, (h["top"] - cy0) * sy),
                     ((h["x1"] - cx0) * sx, (h["top"] - cy0) * sy)], fill=(0, 80, 255), width=5)
        d2.rectangle([((bx0 - cx0) * sx, (by0 - cy0) * sy), ((bx1 - cx0) * sx, (by1 - cy0) * sy)],
                     outline=(0, 0, 0), width=4)
        v_steps = [round((b - a) * k) for a, b in itertools.pairwise(g["_v_centers"])]
        h_steps = [round((b - a) * k) for a, b in itertools.pairwise(g["_h_centers"])]
        title = (f"{g['id']}: V={g['v_count']} (шаги {v_steps}мм) H={g['h_count']} (шаги {h_steps}мм) "
                 f"intersections={g['intersections']} room={g['matched_room_id']} d={g['distance_mm']}мм")
        tile = Image.new("RGB", (crop.width, crop.height + 44), (255, 255, 255))
        tile.paste(crop, (0, 44))
        ImageDraw.Draw(tile).text((8, 6), title, fill=(255, 0, 0), font=f_font)
        tile.save(OUT_REVIEW / "23_grid_example.png")
    else:
        d2 = ImageDraw.Draw(full)
        d2.text((40, 40), "23 grid example: grids=0", fill=(200, 30, 30), font=f_big)
        full.save(OUT_REVIEW / "23_grid_example.png")

    # Шаг 6: CSV
    with open(OUT_REVIEW / "grids_D.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "bbox_pt", "v_count", "h_count", "intersections",
                    "matched_room_id", "matched_room_type", "distance_mm"])
        for g in grids:
            w.writerow([g["id"], ",".join(str(v) for v in g["bbox"]), g["v_count"], g["h_count"],
                        g["intersections"], g["matched_room_id"], g["matched_room_type"], g["distance_mm"]])
    with open(OUT_REVIEW / "bathrooms_audit_D.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["sanitary_id", "area_m2", "n_grids_nearby",
                                          "has_vent", "status", "grid_ids"])
        w.writeheader()
        for a in audit:
            w.writerow({kk: a[kk] for kk in w.fieldnames})
    print(f"saved {OUT_REVIEW}/20–23 PNG + grids_D.csv ({len(grids)}) + bathrooms_audit_D.csv (18)")


if __name__ == "__main__":
    main()
