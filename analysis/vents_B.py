"""TASK 8d-1, подход B: залитые кривые (fill=True) размером 300-500 x 300-500 мм,
aspect <= 2.0, ограниченные стенами v1.0 (>= 3 сторон: стена в пределах 15pt).
Диагностика, production-код не меняет. Запуск: python3 analysis/vents_B.py"""
import json

import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

SIZE_MIN, SIZE_MAX, ASPECT_MAX, SIDE_PT = 300.0, 500.0, 2.0, 15.0


def seg_dist(px_, py_, w):
    """Расстояние от точки до отрезка стены (pt)."""
    ax, ay = (w["c"], w["a"]) if w["orient"] == "v" else (w["a"], w["c"])
    bx, by = (w["c"], w["b"]) if w["orient"] == "v" else (w["b"], w["c"])
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px_ - ax) * dx + (py_ - ay) * dy) / (dx * dx + dy * dy)))
    return ((px_ - ax - t * dx) ** 2 + (py_ - ay - t * dy) ** 2) ** 0.5


def main():
    c = cfg()
    k = mm_per_pt(c)
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    walls = jload("walls_v1.0.json")

    raw, cand = 0, []
    for cv in page.curves:
        if not cv.get("fill"):
            continue
        bx0, by0, bx1, by1 = cv["x0"], cv["top"], cv["x1"], cv["bottom"]
        if bx1 < x0 or bx0 > x1 or by1 < y0 or by0 > y1:
            continue
        w_mm, h_mm = (bx1 - bx0) * k, (by1 - by0) * k
        if not (SIZE_MIN <= w_mm <= SIZE_MAX and SIZE_MIN <= h_mm <= SIZE_MAX):
            continue
        if max(w_mm, h_mm) / min(w_mm, h_mm) > ASPECT_MAX:
            continue
        raw += 1
        cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
        sides = sum(1 for px_, py_ in ((bx0, cy), (bx1, cy), (cx, by0), (cx, by1))
                    if min(seg_dist(px_, py_, w) for w in walls) <= SIDE_PT)
        if sides < 3:
            continue
        cand.append({"bbox": [round(bx0, 1), round(by0, 1), round(bx1, 1), round(by1, 1)],
                     "center": [round(cx, 1), round(cy, 1)], "w_mm": round(w_mm), "h_mm": round(h_mm),
                     "sides": sides})
    cand.sort(key=lambda t: t["center"])
    print(f"B: bbox-filter={raw} bounded(>=3 sides) count_B={len(cand)} (эталон ~22)")

    img = Image.open(OUT / "page.png").convert("RGB")
    sx, sy = img.width / page.width, img.height / page.height
    dr = ImageDraw.Draw(img)
    for w in walls:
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
    img.save(OUT / "vents_B.png")
    (OUT / "vents_B.json").write_text(json.dumps({"count": len(cand), "bbox_filter": raw, "candidates": cand},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved out/vents_B.png, out/vents_B.json")


if __name__ == "__main__":
    main()
