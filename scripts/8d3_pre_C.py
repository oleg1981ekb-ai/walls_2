"""TASK 8d-3-pre-C: matching — вент В СТЕНЕ, не внутри комнаты.

Гипотеза: 13 has_black_fill — тёмная рамка с сеткой (ГОСТ-символ вента);
вент лежит в стене санузла (на границе полигона), а не внутри помещения,
поэтому interior-IoU из 8d-3-pre-A/B его не находит.
Matching: расстояние от bbox вента до ГРАНИЦЫ (полигон) ближайшего санузла:
<50мм → score 1.0 (в стене), 50–500мм → 0.5 (рядом), >500мм → 0.
Sanity по 18 санузлам: OK (1 matched) / MISSING (0) / OVER (2+).
Диагностика (pipeline s1-s11 не изменяется). Вход: B1_13.csv + vents_A.json (bbox),
rooms_typed.json (санузлы), rooms_final.json (все комнаты), out/page.png.
Выход: out/vents_review/16–19 PNG + 2 CSV.

Запуск: python3 scripts/8d3_pre_C.py
"""
import csv
import json
import math
from pathlib import Path

import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

OUT_REVIEW = OUT / "vents_review"
WALL_MM, NEAR_MM = 50.0, 500.0  # пороги match_score


def load_json(name):
    for p in (OUT / name, Path("/tmp") / name):
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"{name} not found in out/ or /tmp/")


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

    def on(p, q, r):  # q на отрезке pr (коллинеарный случай)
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


def rect_to_boundary_mm(bbox, polygon, k):
    """Мин. расстояние (мм) от заполненного bbox до границы полигона:
    0, если ребро полигона пересекает bbox; иначе min по рёбрам bbox."""
    bx0, by0, bx1, by1 = bbox
    corners = [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)]
    edges = [(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    best = 1e18
    n = len(polygon)
    for i in range(n):
        a, b = polygon[i], polygon[(i + 1) % n]
        for e0, e1 in edges:
            d = seg_seg_dist(e0, e1, a, b)
            if d < best:
                best = d
                if best == 0:
                    return 0.0
    return best * k


def main():
    OUT_REVIEW.mkdir(parents=True, exist_ok=True)
    c = cfg()
    k = mm_per_pt(c)
    page = pdfplumber.open(pdf_path(c)).pages[0]
    page_w, page_h = page.width, page.height
    img_page, sx, sy = blended_bg(page_w, page_h)
    f_big, f_small, f_font = get_fonts()

    # Шаг 1: 13 вентов из B1_13.csv, bbox — из vents_A.json (та же нумерация A-001..)
    with open(OUT_REVIEW / "B1_13.csv", encoding="utf-8") as f:
        vent_ids = [r["id"] for r in csv.DictReader(f)]
    all_cands = load_json("vents_A.json")["candidates"]
    by_num = {f"A-{i:03d}": cd for i, cd in enumerate(all_cands, 1)}
    vents = []
    for vid in vent_ids:
        cd = by_num[vid]
        vents.append({"id": vid, "bbox": cd["bbox"], "center": cd["center"], "area_m2": cd["area_m2"]})
    print(f"vents (has_black_fill): {len(vents)}")

    baths = [r for r in jload("rooms_typed.json") if r["type"] == "Санузел"]
    rooms = jload("rooms_final.json")

    # Шаг 2: matching по границе
    for v in vents:
        dists_bath = [(rect_to_boundary_mm(v["bbox"], b["polygon"], k), b["id"]) for b in baths]
        d_bath, bath_id = min(dists_bath)
        dists_room = [(rect_to_boundary_mm(v["bbox"], r["polygon"], k), r["id"], r["type"]) for r in rooms]
        d_room, room_id, room_type = min(dists_room)
        v.update({"nearest_bathroom_id": bath_id, "dist_bathroom_mm": round(d_bath),
                  "nearest_room_id": room_id, "nearest_room_type": room_type,
                  "dist_to_boundary_mm": round(d_room)})
        v["match_score"] = 1.0 if d_bath < WALL_MM else (0.5 if d_bath < NEAR_MM else 0.0)
    matched = [v for v in vents if v["match_score"] > 0]
    print(f"matched (score>0): {len(matched)}/13; в стене (1.0): "
          f"{sum(1 for v in matched if v['match_score'] == 1.0)}")
    for v in vents:
        print(f"  {v['id']}: bath={v['nearest_bathroom_id']} d={v['dist_bathroom_mm']}мм "
              f"score={v['match_score']} | room={v['nearest_room_id']} ({v['nearest_room_type']}) "
              f"d={v['dist_to_boundary_mm']}мм")

    # Шаг 3: sanity по 18 санузлам
    audit = []
    for b in baths:
        ids = [v["id"] for v in matched if v["nearest_bathroom_id"] == b["id"]]
        status = "OVER" if len(ids) >= 2 else ("OK" if ids else "MISSING")
        audit.append({"sanitary_id": b["id"], "area_m2": b["area_m2"], "n_matched": len(ids),
                      "status": status, "matched_ids": ",".join(ids), "_room": b})
    n_ok = sum(1 for a in audit if a["status"] == "OK")
    missing = [a for a in audit if a["status"] == "MISSING"]
    over = [a for a in audit if a["status"] == "OVER"]
    print(f"bathrooms: OK={n_ok} MISSING={len(missing)} {[a['sanitary_id'] for a in missing]} "
          f"OVER={len(over)} {[(a['sanitary_id'], a['matched_ids']) for a in over]}")

    # Шаг 4: визуализация
    colors = {"OK": (0, 170, 0), "MISSING": (220, 30, 30), "OVER": (230, 180, 0)}
    bath_by_id = {b["id"]: b for b in baths}

    def bath_overlay(subset):
        ov = Image.new("RGBA", img_page.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        for a in subset:
            col = colors[a["status"]]
            dr.polygon([(pxx * sx, pyy * sy) for pxx, pyy in a["_room"]["polygon"]],
                       fill=col + (70,), outline=col + (255,), width=4)
        return ov

    def draw_vents(dr, subset):
        for v in subset:
            bx0, by0, bx1, by1 = v["bbox"]
            col = (0, 80, 255) if v["match_score"] > 0 else (160, 160, 160)
            dr.rectangle([bx0 * sx, by0 * sy, bx1 * sx, by1 * sy], outline=col, width=4)

    # 16: аудит + линии вент→matched bathroom
    img = img_page.copy()
    img.paste(Image.alpha_composite(img.convert("RGBA"), bath_overlay(audit)).convert("RGB"), (0, 0))
    dr = ImageDraw.Draw(img)
    for v in matched:
        b = bath_by_id[v["nearest_bathroom_id"]]
        dr.line([v["center"][0] * sx, v["center"][1] * sy,
                 b["pole"][0] * sx, b["pole"][1] * sy], fill=(230, 200, 0), width=3)
    draw_vents(dr, vents)
    for a in audit:
        cx, cy = a["_room"]["pole"][0] * sx, a["_room"]["pole"][1] * sy
        dr.text((cx - 30, cy - 16), f"{a['sanitary_id']}\n{a['status']}", fill=colors[a["status"]], font=f_small)
    dr.text((20, 20), f"16 bathrooms audit C: OK={n_ok} MISSING={len(missing)} OVER={len(over)}",
            fill=(0, 0, 0), font=f_big)
    img.save(OUT_REVIEW / "16_bathrooms_audit_C.png")

    # 17: все 13 вентов на плане + подписи (id + ближайшая комната)
    img = img_page.copy()
    dr = ImageDraw.Draw(img)
    for r in rooms:
        dr.polygon([(pxx * sx, pyy * sy) for pxx, pyy in r["polygon"]], outline=(170, 170, 170), width=2)
    draw_vents(dr, vents)
    for v in vents:
        bx0, by0, _, _ = v["bbox"]
        dr.text((bx0 * sx + 4, by0 * sy - 58),
                f"{v['id']}->{v['nearest_room_id']}({v['nearest_room_type'][:4]}) d={v['dist_to_boundary_mm']}",
                fill=(0, 80, 255), font=f_small)
    dr.text((20, 20), "17 13 vents full plan (синий=bath matched>0, серый=нет)", fill=(0, 80, 255), font=f_big)
    img.save(OUT_REVIEW / "17_13_vents_full_plan.png")

    # 18: zoom первых 4 (полный контраст — тёмная рамка)
    full = Image.open(OUT / "page.png").convert("RGB")
    tiles = []
    for v in vents[:4]:
        bx0, by0, bx1, by1 = v["bbox"]
        pad = 40
        cx0, cy0 = max(bx0 - pad, 0), max(by0 - pad, 0)
        crop = full.crop((round(cx0 * sx), round(cy0 * sy),
                          round(min(bx1 + pad, page_w) * sx), round(min(by1 + pad, page_h) * sy)))
        d2 = ImageDraw.Draw(crop)
        d2.rectangle([(bx0 - cx0) * sx, (by0 - cy0) * sy, (bx1 - cx0) * sx, (by1 - cy0) * sy],
                     outline=(255, 0, 0), width=4)
        title = (f"{v['id']} bath={v['nearest_bathroom_id']} d={v['dist_bathroom_mm']}мм "
                 f"score={v['match_score']} room={v['nearest_room_id']}")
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
        zoom.save(OUT_REVIEW / "18_black_zoom_4.png")

    # 19: только MISSING
    img = img_page.copy()
    img.paste(Image.alpha_composite(img.convert("RGBA"), bath_overlay(missing)).convert("RGB"), (0, 0))
    dr = ImageDraw.Draw(img)
    for a in missing:
        cx, cy = a["_room"]["pole"][0] * sx, a["_room"]["pole"][1] * sy
        nearest = min(vents, key=lambda v: rect_to_boundary_mm(v["bbox"], a["_room"]["polygon"], k)) \
            if vents else None
        label = f"{a['sanitary_id']} near={nearest['id']}({nearest['dist_bathroom_mm']}мм)" if nearest else a["sanitary_id"]
        dr.text((cx - 30, cy - 16), label, fill=(220, 30, 30), font=f_small)
    dr.text((20, 20), f"19 MISSING (C) (n={len(missing)})", fill=(220, 30, 30), font=f_big)
    img.save(OUT_REVIEW / "19_missing_C.png")

    # Шаг 5: CSV
    with open(OUT_REVIEW / "C_13_matched.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "x_pt", "y_pt", "area_m2", "nearest_room_id",
                                          "nearest_room_type", "nearest_bathroom_id",
                                          "dist_to_boundary_mm", "dist_bathroom_mm", "match_score"])
        w.writeheader()
        for v in vents:
            w.writerow({"id": v["id"], "x_pt": v["center"][0], "y_pt": v["center"][1],
                        "area_m2": v["area_m2"], "nearest_room_id": v["nearest_room_id"],
                        "nearest_room_type": v["nearest_room_type"],
                        "nearest_bathroom_id": v["nearest_bathroom_id"],
                        "dist_to_boundary_mm": v["dist_to_boundary_mm"],
                        "dist_bathroom_mm": v["dist_bathroom_mm"], "match_score": v["match_score"]})
    with open(OUT_REVIEW / "bathrooms_audit_C.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["sanitary_id", "area_m2", "n_matched", "status", "matched_ids"])
        w.writeheader()
        for a in audit:
            w.writerow({kk: a[kk] for kk in w.fieldnames})
    print(f"saved {OUT_REVIEW}/16–19 PNG + C_13_matched.csv (13) + bathrooms_audit_C.csv (18)")


if __name__ == "__main__":
    main()
