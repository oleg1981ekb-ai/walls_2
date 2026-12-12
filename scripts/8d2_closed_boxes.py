"""TASK 8d-2: замкнутые 360-мм коробки вентканалов на page_004.

Гипотеза: вентканал = замкнутая коробка из 4 стен по 360 мм (SPEC §7).
Маска строится ТОЛЬКО из walls_v1.0 kind=vent (как в s7_contours, K=2),
connectedComponents(mask==0), затем 5-шаговый фильтр с count на каждом шаге.
Диагностика: production-код (s1/s7/s8) не изменяется.

Запуск: python3 scripts/8d2_closed_boxes.py
Выход: out/vents_8d2.json, out/vents_8d2.png
"""
import json

import cv2
import numpy as np
import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

K = 2  # px/pt, как s7_contours
AREA_MIN, AREA_MAX = 0.1, 0.5          # м²
BBOX_MIN, BBOX_MAX = 250.0, 600.0      # мм
ASPECT_MAX = 2.0
EDGE_TOL_PT = 10.0                     # допуск стены у края bbox (шаг d)
EDGE_OV_FRAC = 0.5                     # стена перекрывает >= 50% стороны bbox
IOU_MAX = 0.1                          # доля области внутри rooms_final (шаг e)


def edge_covered(walls_v, walls_h, bx0, by0, bx1, by1):
    """Шаг d: у каждого края bbox есть 360-стена в пределах 10pt,
    перекрывающая >= 50% стороны. Возвращает (все_4, [left, right, top, bottom])."""
    def covers_v(x_edge):
        for w in walls_v:
            if abs(w["c"] - x_edge) <= EDGE_TOL_PT:
                ov = min(w["b"], by1) - max(w["a"], by0)
                if ov >= EDGE_OV_FRAC * (by1 - by0):
                    return True
        return False

    def covers_h(y_edge):
        for w in walls_h:
            if abs(w["c"] - y_edge) <= EDGE_TOL_PT:
                ov = min(w["b"], bx1) - max(w["a"], bx0)
                if ov >= EDGE_OV_FRAC * (bx1 - bx0):
                    return True
        return False

    sides = [covers_v(bx0), covers_v(bx1), covers_h(by0), covers_h(by1)]
    return all(sides), sides


def main():
    c = cfg()
    k = mm_per_pt(c)
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    walls = jload("walls_v1.0.json")
    vents = [w for w in walls if w["kind"] == "vent" and w["mm"] == 360]
    walls_v = [w for w in vents if w["orient"] == "v"]
    walls_h = [w for w in vents if w["orient"] == "h"]
    w_px, h_px = int((x1 - x0) * K), int((y1 - y0) * K)

    def px(x, y):
        return round((x - x0) * K), round((y - y0) * K)

    # Шаг 1: маска ТОЛЬКО из kind=vent 360mm (прямоугольники как в s7_contours)
    mask = np.zeros((h_px, w_px), np.uint8)
    for w in vents:
        half = w["mm"] / k / 2 + 0.3
        if w["orient"] == "v":
            cv2.rectangle(mask, px(w["c"] - half, w["a"]), px(w["c"] + half, w["b"]), 255, -1)
        else:
            cv2.rectangle(mask, px(w["a"], w["c"] - half), px(w["b"], w["c"] + half), 255, -1)
    # Шаг 2: закрыть микро-зазоры в углах коробок (морфологическое замыкание 3x3)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))

    # Шаг 3: свободные области между 360-стенами
    n, lab, stats, cent = cv2.connectedComponentsWithStats((mask == 0).astype(np.uint8), connectivity=4)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist())
    regions = []
    for i in range(1, n):
        if i in border:
            continue
        bx, by = stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_TOP]
        bw, bh = stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT]
        regions.append({
            "label": int(i), "center": [round(cent[i][0] / K + x0, 1), round(cent[i][1] / K + y0, 1)],
            "bbox": [round(bx / K + x0, 1), round(by / K + y0, 1),
                     round((bx + bw) / K + x0, 1), round((by + bh) / K + y0, 1)],
            "area_m2": round(stats[i, cv2.CC_STAT_AREA] / K ** 2 * k * k / 1e6, 3),
            "w_mm": round(bw / K * k), "h_mm": round(bh / K * k),
        })
    counts = {"N_raw": len(regions)}

    # Шаг 4a: площадь 0.1–0.5 м²
    step = [r for r in regions if AREA_MIN <= r["area_m2"] <= AREA_MAX]
    counts["N_area"] = len(step)
    # Шаг 4b: bbox 250–600 мм по обеим осям
    step = [r for r in step if BBOX_MIN <= r["w_mm"] <= BBOX_MAX and BBOX_MIN <= r["h_mm"] <= BBOX_MAX]
    counts["N_bbox"] = len(step)
    # Шаг 4c: aspect ≤ 2.0
    for r in step:
        r["aspect"] = round(max(r["w_mm"], r["h_mm"]) / min(r["w_mm"], r["h_mm"]), 2)
    step = [r for r in step if r["aspect"] <= ASPECT_MAX]
    counts["N_aspect"] = len(step)
    # Шаг 4d: проверка 4×360mm по краям bbox
    step4 = []
    for r in step:
        ok, sides = edge_covered(walls_v, walls_h, *r["bbox"])
        r["sides"] = sides
        if ok:
            step4.append(r)
    counts["N_4walls"] = len(step4)
    # Шаг 4e: вне rooms_final (доля области внутри комнат < 0.1)
    room_mask = np.zeros((h_px, w_px), np.uint8)
    for rm in jload("rooms_final.json"):
        pts = np.array([px(px_, py_) for px_, py_ in rm["polygon"]], np.int32)
        cv2.fillPoly(room_mask, [pts], 1)
    final = []
    for r in step4:
        bx0, by0, bx1, by1 = r["bbox"]
        bx, by = round((bx0 - x0) * K), round((by0 - y0) * K)
        comps = (lab[by:round((by1 - y0) * K), bx:round((bx1 - x0) * K)] == r["label"])
        overlap = (comps & (room_mask[by:round((by1 - y0) * K), bx:round((bx1 - x0) * K)] == 1)).sum() \
            / max(comps.sum(), 1)
        r["room_overlap"] = round(float(overlap), 3)
        if overlap < IOU_MAX:
            final.append(r)
    counts["N_final"] = len(final)
    print(" -> ".join(f"{key}={counts[key]}" for key in
                      ("N_raw", "N_area", "N_bbox", "N_aspect", "N_4walls", "N_final")),
          "(эталон ~22)")

    page = pdfplumber.open(pdf_path(c)).pages[0]
    img = Image.open(OUT / "page.png").convert("RGB")
    sx, sy = img.width / page.width, img.height / page.height
    dr = ImageDraw.Draw(img)
    for w in walls:
        half = w["mm"] / k / 2
        r = ((w["c"] - half, w["a"], w["c"] + half, w["b"]) if w["orient"] == "v"
             else (w["a"], w["c"] - half, w["b"], w["c"] + half))
        col = (255, 127, 0) if w["kind"] == "vent" else (180, 180, 180)
        dr.rectangle([r[0] * sx, r[1] * sy, r[2] * sx, r[3] * sy], outline=col, width=1)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    for j, r in enumerate(final):
        bx0, by0, bx1, by1 = r["bbox"]
        dr.rectangle([bx0 * sx, by0 * sy, bx1 * sx, by1 * sy], outline=(255, 0, 0), width=4)
        dr.text((bx0 * sx + 3, by0 * sy - 28), str(j), fill=(255, 0, 0), font=font)
    img.save(OUT / "vents_8d2.png")
    out = [{"id": f"V{j:02d}", **r} for j, r in enumerate(final)]
    (OUT / "vents_8d2.json").write_text(
        json.dumps({"counts": counts, "vents": len(vents), "candidates": out},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"saved out/vents_8d2.png, out/vents_8d2.json (N_final={len(final)})")


if __name__ == "__main__":
    main()
