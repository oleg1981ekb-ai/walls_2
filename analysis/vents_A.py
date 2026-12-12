"""TASK 8d-1, подход A: малые замкнутые области из ВСЕХ линий листа (1px),
фильтр area 0.05-2 м², aspect <= 2.5, вне rooms_final (IoU > 0.1), < 3 м до санузла.
Диагностика, production-код не меняет. Запуск: python3 analysis/vents_A.py"""
import json

import cv2
import numpy as np
import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path
from walls_2.s1_walls import raw_segments

K = 2  # пикселей на pt, как s7_contours
AREA_MIN, AREA_MAX, ASPECT_MAX = 0.05, 2.0, 2.5
BATH_MAX_MM = 3000.0


def main():
    c = cfg()
    k = mm_per_pt(c)
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    w_px, h_px = int((x1 - x0) * K), int((y1 - y0) * K)

    def px(x, y):
        return round((x - x0) * K), round((y - y0) * K)

    mask = np.zeros((h_px, w_px), np.uint8)
    for sx0, sy0, sx1, sy1 in raw_segments(page):  # все линии/рёбра/ломаные, 1px
        if max(sx0, sx1) < x0 or min(sx0, sx1) > x1 or max(sy0, sy1) < y0 or min(sy0, sy1) > y1:
            continue
        cv2.line(mask, px(max(sx0, x0), max(sy0, y0)), px(min(sx1, x1), min(sy1, y1)), 255, 1)
    n, lab, stats, cent = cv2.connectedComponentsWithStats((mask == 0).astype(np.uint8), connectivity=4)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist())

    room_mask = np.zeros((h_px, w_px), np.uint8)  # rooms_final для исключения IoU > 0.1
    for r in jload("rooms_final.json"):
        pts = np.array([px(px_, py_) for px_, py_ in r["polygon"]], np.int32)
        cv2.fillPoly(room_mask, [pts], 1)
    baths = [r["bbox"] for r in jload("rooms_typed.json") if r["type"] == "Санузел"]

    def dist_to_bath(cx, cy):
        best = 1e18
        for bx0, by0, bx1, by1 in baths:
            dx = max(bx0 - cx, 0, cx - bx1)
            dy = max(by0 - cy, 0, cy - by1)
            best = min(best, (dx * dx + dy * dy) ** 0.5 * k)
        return best

    cand, stats_all = [], {"components": n - 1, "area_aspect": 0, "not_room": 0}
    for i in range(1, n):
        if i in border:
            continue
        area_m2 = stats[i, cv2.CC_STAT_AREA] / K ** 2 * k * k / 1e6
        bw = stats[i, cv2.CC_STAT_WIDTH] / K
        bh = stats[i, cv2.CC_STAT_HEIGHT] / K
        if not (AREA_MIN <= area_m2 <= AREA_MAX) or max(bw, bh) / max(min(bw, bh), 0.1) > ASPECT_MAX:
            continue
        stats_all["area_aspect"] += 1
        bx, by, bw_px, bh_px = (stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_TOP],
                                stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT])
        comp = (lab[by:by + bh_px, bx:bx + bw_px] == i)
        overlap = (comp & (room_mask[by:by + bh_px, bx:bx + bw_px] == 1)).sum() / max(comp.sum(), 1)
        if overlap > 0.1:
            continue
        stats_all["not_room"] += 1
        cx, cy = cent[i][0] / K + x0, cent[i][1] / K + y0
        d = dist_to_bath(cx, cy)
        if d >= BATH_MAX_MM:
            continue
        cand.append({"bbox": [round(bx / K + x0, 1), round(by / K + y0, 1),
                              round((bx + bw_px) / K + x0, 1), round((by + bh_px) / K + y0, 1)],
                     "center": [round(cx, 1), round(cy, 1)], "area_m2": round(area_m2, 3),
                     "dist_bath_mm": round(d)})
    cand.sort(key=lambda t: t["center"])
    print(f"A: components={stats_all['components']} area+aspect={stats_all['area_aspect']} "
          f"not_room={stats_all['not_room']} count_A={len(cand)} (эталон ~22)")

    img = Image.open(OUT / "page.png").convert("RGB")
    sx, sy = img.width / page.width, img.height / page.height
    dr = ImageDraw.Draw(img)
    for w in jload("walls_v1.0.json"):
        half = w["mm"] / k / 2
        r = ((w["c"] - half, w["a"], w["c"] + half, w["b"]) if w["orient"] == "v"
             else (w["a"], w["c"] - half, w["b"], w["c"] + half))
        dr.rectangle([r[0] * sx, r[1] * sy, r[2] * sx, r[3] * sy], outline=(180, 180, 180), width=1)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    for j, cd in enumerate(cand):
        bx0, by0, bx1, by1 = cd["bbox"]
        dr.rectangle([bx0 * sx, by0 * sy, bx1 * sx, by1 * sy], outline=(255, 0, 0), width=4)
        dr.text((bx0 * sx + 3, by0 * sy - 28), str(j), fill=(255, 0, 0), font=font)
    img.save(OUT / "vents_A.png")
    (OUT / "vents_A.json").write_text(json.dumps({"count": len(cand), "stats": stats_all, "candidates": cand},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved out/vents_A.png, out/vents_A.json")


if __name__ == "__main__":
    main()
