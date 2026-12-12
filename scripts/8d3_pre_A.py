"""TASK 8d-3-pre-A: vertical slice A1 — венты ВНУТРИ санузлов + фильтр «чёрный блок».

Гипотеза архитектора: вент = сплошной чёрный блок (заливка/очень толстые линии ≥0.7pt),
а не пара тонких линий. Норма: каждый из 18 санузлов содержит ≥1 вент → A1 ≈ 18.
Диагностика (pipeline s1-s11 не изменяется). Вход: vents_A.json (88 кандидатов A),
rooms_typed.json (18 санузлов), out/page.png. Выход: out/vents_review/08–11 PNG + 2 CSV.

Запуск: python3 scripts/8d3_pre_A.py
"""
import csv
import json
from pathlib import Path

import cv2
import numpy as np
import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

OUT_REVIEW = OUT / "vents_review"
K = 2  # px/pt для растеризации, как s7
BLACK_LUM, BLACK_RATIO_MIN, LW_MIN = 50, 0.4, 0.7
IOU_MIN, AREA_MAX = 0.5, 0.5           # м²
ADJ_GAP_MM = 100.0                     # соседство bbox для adjacent_A (bonus, шаг 3)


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


def seg_len(l):
    return ((l["x1"] - l["x0"]) ** 2 + (l["bottom"] - l["top"]) ** 2) ** 0.5


def black_block_features(cd, page, gray, sx, sy):
    """Шаг 1: black_ratio по page.png, has_black_fill (filled rect/curve чёрный внутри bbox),
    linewidth_a/b двух самых длинных исходных линий, пересекающих bbox."""
    bx0, by0, bx1, by1 = cd["bbox"]
    crop = gray[max(0, round(by0 * sy)):round(by1 * sy), max(0, round(bx0 * sx)):round(bx1 * sx)]
    black_ratio = float((crop < BLACK_LUM).mean()) if crop.size else 0.0

    def inside(o):
        cx, cy = (o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2
        return bx0 <= cx <= bx1 and by0 <= cy <= by1

    has_fill = any(o.get("fill") and o.get("non_stroking_color") == (0, 0, 0)
                   for o in list(page.rects) + list(page.curves) if inside(o))
    src = [l for l in page.lines
           if not (l["x1"] < bx0 or l["x0"] > bx1 or l["bottom"] < by0 or l["top"] > by1)]
    src.sort(key=seg_len, reverse=True)
    lw = [round(src[i].get("linewidth") or 0, 2) if i < len(src) else 0.0 for i in (0, 1)]
    max_lw = max(lw)
    is_bb = bool((has_fill and black_ratio > BLACK_RATIO_MIN) or max_lw >= LW_MIN)
    return {"black_ratio": round(black_ratio, 3), "has_black_fill": bool(has_fill),
            "linewidth_a": lw[0], "linewidth_b": lw[1], "max_linewidth": max_lw,
            "is_black_block": is_bb}


def main():
    OUT_REVIEW.mkdir(parents=True, exist_ok=True)
    c = cfg()
    k = mm_per_pt(c)
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    page_w, page_h = page.width, page.height
    img_page, sx, sy = blended_bg(page_w, page_h)
    gray = np.asarray(Image.open(OUT / "page.png").convert("L"))

    cands = load_json("vents_A.json")["candidates"]
    for i, cd in enumerate(cands, 1):
        cd["id"] = f"A-{i:03d}"
        cd.update(black_block_features(cd, page, gray, sx, sy))
    n_bb = sum(1 for cd in cands if cd["is_black_block"])
    n_fill = sum(1 for cd in cands if cd["has_black_fill"])
    n_lw = sum(1 for cd in cands if cd["max_linewidth"] >= LW_MIN)
    n_dark = sum(1 for cd in cands if cd["black_ratio"] > BLACK_RATIO_MIN)
    print(f"black_block: has_black_fill={n_fill} max_lw>=0.7: {n_lw} black_ratio>0.4: {n_dark} "
          f"-> is_black_block={n_bb}/88")

    # Шаг 2: A1 внутри санузла (IoU of A по bbox-маске)
    baths = [r for r in jload("rooms_typed.json") if r["type"] == "Санузел"]
    w_px, h_px = int((x1 - x0) * K), int((y1 - y0) * K)

    def px(X, Y):
        return round((X - x0) * K), round((Y - y0) * K)

    bath_masks = {}
    for b in baths:
        m = np.zeros((h_px, w_px), np.uint8)
        pts = np.array([px(px_, py_) for px_, py_ in b["polygon"]], np.int32)
        cv2.fillPoly(m, [pts], 1)
        bath_masks[b["id"]] = m
    for cd in cands:
        bx0, by0, bx1, by1 = cd["bbox"]
        ax0, ay0 = round((bx0 - x0) * K), round((by0 - y0) * K)
        ax1, ay1 = round((bx1 - x0) * K), round((by1 - y0) * K)
        area_px = max((ax1 - ax0) * (ay1 - ay0), 1)
        best_id, best_iou = None, 0.0
        for b in baths:
            inter = int(bath_masks[b["id"]][ay0:ay1, ax0:ax1].sum())
            iou = inter / area_px
            if iou > best_iou:
                best_id, best_iou = b["id"], iou
        cd["bathroom_id"], cd["iou_of_A"] = best_id, round(best_iou, 3)
        cd["is_A1"] = bool(best_iou > IOU_MIN and cd["area_m2"] < AREA_MAX and cd["is_black_block"])
    a1 = [cd for cd in cands if cd["is_A1"]]
    print(f"A1_inside={len(a1)} (из is_black_block={n_bb})")

    # Шаги 3-4: sanity check по 18 санузлам + adjacent для MISSING
    def rect_gap_mm(a_bbox, b_bbox):
        gx = max(b_bbox[0] - a_bbox[2], a_bbox[0] - b_bbox[2], 0)
        gy = max(b_bbox[1] - a_bbox[3], a_bbox[1] - b_bbox[3], 0)
        return (gx * gx + gy * gy) ** 0.5 * k

    audit = []
    for b in baths:
        inside = [cd for cd in a1 if cd["bathroom_id"] == b["id"]]
        status = "OK" if len(inside) == 1 else ("MISSING" if not inside else "OVER")
        adj_ids = []
        if status == "MISSING":
            adj_ids = [cd["id"] for cd in cands
                       if cd["bathroom_id"] != b["id"] and rect_gap_mm(cd["bbox"], b["bbox"]) <= ADJ_GAP_MM]
        audit.append({"sanitary_id": b["id"], "area_m2": b["area_m2"], "n_A1": len(inside),
                      "has_A1": bool(inside), "adjacent_A_count": len(adj_ids), "status": status,
                      "A1_ids": ",".join(cd["id"] for cd in inside),
                      "note": ("adjacent: " + ",".join(adj_ids)) if adj_ids else "", "_room": b})
    n_ok = sum(1 for a in audit if a["status"] == "OK")
    missing = [a for a in audit if a["status"] == "MISSING"]
    over = [a for a in audit if a["status"] == "OVER"]
    print(f"bathrooms: OK={n_ok} MISSING={len(missing)} {[a['sanitary_id'] for a in missing]} "
          f"OVER={len(over)} {[(a['sanitary_id'], a['n_A1']) for a in over]}")

    # Шаг 5: визуализация
    f_big, f_small, f_font = get_fonts()
    colors = {"OK": (0, 170, 0), "MISSING": (220, 30, 30), "OVER": (230, 180, 0)}

    def bath_overlay(audit_subset):
        ov = Image.new("RGBA", img_page.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        for a in audit_subset:
            col = colors[a["status"]]
            pts = [(pxx * sx, pyy * sy) for pxx, pyy in a["_room"]["polygon"]]
            dr.polygon(pts, fill=col + (70,), outline=col + (255,), width=4)
        return ov

    # 08: аудит всех 18
    img = img_page.copy()
    img.paste(Image.alpha_composite(img.convert("RGBA"), bath_overlay(audit)).convert("RGB"), (0, 0))
    dr = ImageDraw.Draw(img)
    for a in audit:
        cx, cy = a["_room"]["pole"][0] * sx, a["_room"]["pole"][1] * sy
        dr.text((cx - 30, cy - 16), f"{a['sanitary_id']}\n{a['status']}", fill=colors[a["status"]], font=f_small)
    dr.text((20, 20), f"08 bathrooms audit: OK={n_ok} MISSING={len(missing)} OVER={len(over)}",
            fill=(0, 0, 0), font=f_big)
    img.save(OUT_REVIEW / "08_bathrooms_audit.png")

    # 09: A1 внутри
    img = img_page.copy()
    dr = ImageDraw.Draw(img)
    for b in baths:
        pts = [(pxx * sx, pyy * sy) for pxx, pyy in b["polygon"]]
        dr.polygon(pts, outline=(120, 120, 120), width=3)
    for i, cd in enumerate(a1, 1):
        cx, cy = cd["center"][0] * sx, cd["center"][1] * sy
        dr.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], outline=(0, 80, 255), width=5)
        dr.text((cx + 14, cy - 36), f"{i} {cd['id']}", fill=(0, 80, 255), font=f_small)
    dr.text((20, 20), f"09 A1 inside bathrooms (n={len(a1)})", fill=(0, 80, 255), font=f_big)
    img.save(OUT_REVIEW / "09_A1_inside.png")

    # 10: zoom на первые ≤4 A1 (полная контрастность page.png — «видно чёрный блок»)
    full = Image.open(OUT / "page.png").convert("RGB")
    zoom_src = a1[:4]
    tiles = []
    for cd in zoom_src:
        bx0, by0, bx1, by1 = cd["bbox"]
        pad = 60
        crop = full.crop((round(max(bx0 - pad, 0) * sx), round(max(by0 - pad, 0) * sy),
                          round(min(bx1 + pad, page_w) * sx), round(min(by1 + pad, page_h) * sy)))
        d2 = ImageDraw.Draw(crop)
        d2.rectangle([(bx0 - max(bx0 - pad, 0)) * sx, (by0 - max(by0 - pad, 0)) * sy,
                      (bx1 - max(bx0 - pad, 0)) * sx, (by1 - max(by0 - pad, 0)) * sy],
                     outline=(255, 0, 0), width=5)
        title = f"{cd['id']} in {cd['bathroom_id']}: black_ratio={cd['black_ratio']} lw={cd['max_linewidth']}"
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
        zoom.save(OUT_REVIEW / "10_A1_black_zoom.png")
    else:
        draw = ImageDraw.Draw(full)
        draw.text((40, 40), "10 zoom: A1=0 — нечего показать", fill=(200, 30, 30), font=f_big)
        full.save(OUT_REVIEW / "10_A1_black_zoom.png")

    # 11: только MISSING
    img = img_page.copy()
    img.paste(Image.alpha_composite(img.convert("RGBA"), bath_overlay(missing)).convert("RGB"), (0, 0))
    dr = ImageDraw.Draw(img)
    for a in missing:
        cx, cy = a["_room"]["pole"][0] * sx, a["_room"]["pole"][1] * sy
        dr.text((cx - 30, cy - 16), f"{a['sanitary_id']} adj={a['adjacent_A_count']}", fill=(220, 30, 30), font=f_small)
    dr.text((20, 20), f"11 MISSING bathrooms (n={len(missing)})", fill=(220, 30, 30), font=f_big)
    img.save(OUT_REVIEW / "11_bathrooms_missing.png")

    # Шаг 6: CSV
    with open(OUT_REVIEW / "A1_inside.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "bathroom_id", "x_pt", "y_pt", "area_m2", "black_ratio", "has_black_fill",
                    "linewidth_a", "linewidth_b", "max_linewidth", "is_black_block", "iou_of_A"])
        for cd in a1:
            w.writerow([cd["id"], cd["bathroom_id"], cd["center"][0], cd["center"][1], cd["area_m2"],
                        cd["black_ratio"], cd["has_black_fill"], cd["linewidth_a"], cd["linewidth_b"],
                        cd["max_linewidth"], cd["is_black_block"], cd["iou_of_A"]])
    with open(OUT_REVIEW / "bathrooms_audit.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["sanitary_id", "area_m2", "n_A1", "has_A1",
                                          "adjacent_A_count", "status", "A1_ids", "note"])
        w.writeheader()
        for a in audit:
            w.writerow({kk: a[kk] for kk in w.fieldnames})
    print(f"saved {OUT_REVIEW}/08–11 PNG + A1_inside.csv ({len(a1)}) + bathrooms_audit.csv (18)")


if __name__ == "__main__":
    main()
