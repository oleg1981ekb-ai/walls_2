"""TASK 8d-1, подход D: текстовые метки 'В'/'ВК'/'В1'..'В4' (extract_words)
+ малая замкнутая область рядом (логика подхода A, без фильтра санузлов).
Диагностика, production-код не меняет. Запуск: python3 analysis/vents_D.py"""
import json
import re

import cv2
import numpy as np
import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path
from walls_2.s1_walls import raw_segments

K = 2
LEDGE_PT = 20.0  # область в пределах 20pt от центра слова
WORD_RE = re.compile(r"^В(К[1-4]?|[1-4])?$")
NEAR_RE = re.compile(r"^В[0-9]")  # напр. В2,5 — не метка канала, но фиксируем отдельно


def small_regions(page, c, k, x0, y0, x1, y1):
    """Малые замкнутые области (area 0.05-2 м², aspect <= 2.5) из всех линий, 1px."""
    w_px, h_px = int((x1 - x0) * K), int((y1 - y0) * K)
    mask = np.zeros((h_px, w_px), np.uint8)
    for sx0, sy0, sx1, sy1 in raw_segments(page):
        if max(sx0, sx1) < x0 or min(sx0, sx1) > x1 or max(sy0, sy1) < y0 or min(sy0, sy1) > y1:
            continue
        cv2.line(mask, (round((max(sx0, x0) - x0) * K), round((max(sy0, y0) - y0) * K)),
                 (round((min(sx1, x1) - x0) * K), round((min(sy1, y1) - y0) * K)), 255, 1)
    n, lab, stats, _ = cv2.connectedComponentsWithStats((mask == 0).astype(np.uint8), connectivity=4)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist())
    out = []
    for i in range(1, n):
        if i in border:
            continue
        area_m2 = stats[i, cv2.CC_STAT_AREA] / K ** 2 * k * k / 1e6
        bw, bh = stats[i, cv2.CC_STAT_WIDTH] / K, stats[i, cv2.CC_STAT_HEIGHT] / K
        if 0.05 <= area_m2 <= 2.0 and max(bw, bh) / max(min(bw, bh), 0.1) <= 2.5:
            bx, by = stats[i, cv2.CC_STAT_LEFT] / K + x0, stats[i, cv2.CC_STAT_TOP] / K + y0
            out.append({"bbox": [round(bx, 1), round(by, 1), round(bx + bw, 1), round(by + bh, 1)],
                        "center": [round(bx + bw / 2, 1), round(by + bh / 2, 1)], "area_m2": round(area_m2, 3)})
    return out


def main():
    c = cfg()
    k = mm_per_pt(c)
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    words = page.extract_words()
    hits = [w for w in words if WORD_RE.match(w["text"])]
    near_miss = [w["text"] for w in words if NEAR_RE.match(w["text"]) and not WORD_RE.match(w["text"])]
    regions = small_regions(page, c, k, x0, y0, x1, y1)

    cand = []
    for w in hits:
        cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
        near = [r for r in regions if abs(r["center"][0] - cx) <= LEDGE_PT and abs(r["center"][1] - cy) <= LEDGE_PT]
        cand.append({"word": w["text"], "bbox": [round(w["x0"], 1), round(w["top"], 1), round(w["x1"], 1), round(w["bottom"], 1)],
                     "center": [round(cx, 1), round(cy, 1)], "regions_near": len(near),
                     "region": near[0] if near else None})
    found = [cd for cd in cand if cd["regions_near"] > 0]
    print(f"D: words={len(words)} label_matches={len(hits)} near_miss={near_miss} "
          f"with_region count_D={len(found)} (эталон ~22)")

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
        col = (255, 0, 0) if cd["regions_near"] else (0, 0, 255)
        dr.rectangle([bx0 * sx, by0 * sy, bx1 * sx, by1 * sy], outline=col, width=4)
        dr.text((bx0 * sx + 3, by0 * sy - 28), f"{j}:{cd['word']}", fill=col, font=font)
        if cd["region"]:
            rx0, ry0, rx1, ry1 = cd["region"]["bbox"]
            dr.rectangle([rx0 * sx, ry0 * sy, rx1 * sx, ry1 * sy], outline=(255, 0, 0), width=4)
    img.save(OUT / "vents_D.png")
    (OUT / "vents_D.json").write_text(json.dumps({"count": len(found), "label_matches": len(cand),
                                                  "near_miss": near_miss, "candidates": cand},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved out/vents_D.png, out/vents_D.json")


if __name__ == "__main__":
    main()
