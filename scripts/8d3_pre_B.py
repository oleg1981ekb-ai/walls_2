"""TASK 8d-3-pre-B: гипотеза B — вент = A-пустота + обводка 360мм (не сама пустота).

B1: 13 кандидатов A с has_black_fill (чёрная заливка rect/curve внутри bbox);
для каждого обводка = bbox, расширенный на 360мм/35.2 ≈ 10.2pt с каждой стороны;
iou_of_obvodka с полигоном санузла > 0.5 → B1.
B2: растровый анализ page.png внутри 18 санузлов — threshold <50, closing,
connectedComponents на чёрных пятнах; фильтр area/bbox/black_ratio.
Sanity: OK (1 блок) / MISSING (0) / OVER (2+) по 18 санузлам.
Диагностика (pipeline s1-s11 не изменяется). Вход: vents_A.json (88 A),
rooms_typed.json (18 санузлов), out/page.png. Выход: out/vents_review/12–15 PNG + 2 CSV.

Запуск: python3 scripts/8d3_pre_B.py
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
K = 2                       # px/pt растеризации, как s7
OBVODKA_PT = 360.0 / 35.2   # 10.227pt с каждой стороны
IOU_MIN = 0.5
B2_AREA = (0.05, 0.5)       # м²
B2_BBOX = (250.0, 600.0)    # мм
B2_RATIO = 0.35
CLOSE_KERNEL = 7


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


def has_black_fill(cd, page):
    bx0, by0, bx1, by1 = cd["bbox"]

    def inside(o):
        cx, cy = (o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2
        return bx0 <= cx <= bx1 and by0 <= cy <= by1

    return any(o.get("fill") and o.get("non_stroking_color") == (0, 0, 0)
               for o in list(page.rects) + list(page.curves) if inside(o))


def main():
    OUT_REVIEW.mkdir(parents=True, exist_ok=True)
    c = cfg()
    k = mm_per_pt(c)
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    page_w, page_h = page.width, page.height
    img_page, sx, sy = blended_bg(page_w, page_h)
    gray = np.asarray(Image.open(OUT / "page.png").convert("L"))
    f_big, f_small, f_font = get_fonts()

    cands = load_json("vents_A.json")["candidates"]
    for i, cd in enumerate(cands, 1):
        cd["id"] = f"A-{i:03d}"
    sel = [cd for cd in cands if has_black_fill(cd, page)]
    print(f"has_black_fill кандидатов: {len(sel)} (ожидается 13)")

    baths = [r for r in jload("rooms_typed.json") if r["type"] == "Санузел"]
    w_px, h_px = int((x1 - x0) * K), int((y1 - y0) * K)

    def px(X, Y):
        return round((X - x0) * K), round((Y - y0) * K)

    bath_masks = {}
    for b in baths:
        m = np.zeros((h_px, w_px), np.uint8)
        cv2.fillPoly(m, [np.array([px(a, b2) for a, b2 in b["polygon"]], np.int32)], 1)
        bath_masks[b["id"]] = m

    # Шаг 1-2: B1 — обводка bbox+360мм vs санузел
    for cd in sel:
        bx0, by0, bx1, by1 = cd["bbox"]
        ob = [bx0 - OBVODKA_PT, by0 - OBVODKA_PT, bx1 + OBVODKA_PT, by1 + OBVODKA_PT]
        cd["obvodka"] = [round(v, 1) for v in ob]
        ox0, oy0 = px(ob[0], ob[1])
        ox1, oy1 = px(ob[2], ob[3])
        area_px = max((ox1 - ox0) * (oy1 - oy0), 1)
        best_id, best_iou = None, 0.0
        for b in baths:
            iou = int(bath_masks[b["id"]][oy0:oy1, ox0:ox1].sum()) / area_px
            if iou > best_iou:
                best_id, best_iou = b["id"], iou
        cd["bathroom_id"], cd["iou_obvod"] = best_id, round(float(best_iou), 3)
        cd["has_B1"] = bool(best_iou > IOU_MIN)
    b1 = [cd for cd in sel if cd["has_B1"]]
    print(f"B1_inside (iou_obvod>0.5): {len(b1)} -> {[cd['bathroom_id'] for cd in b1]}")

    # Шаг 3: B2 — чёрные блоки растра внутри каждого санузла
    b2_counts = {}
    for b in baths:
        bx0, by0, bx1, by1 = b["bbox"]
        crop = gray[round(by0 * sy):round(by1 * sy), round(bx0 * sx):round(bx1 * sx)]
        black = (crop < 50).astype(np.uint8)
        black = cv2.morphologyEx(black, cv2.MORPH_CLOSE, np.ones((CLOSE_KERNEL, CLOSE_KERNEL), np.uint8))
        n, _, stats, _ = cv2.connectedComponentsWithStats(black, connectivity=8)
        cnt = 0
        for i in range(1, n):
            bw_mm = stats[i, cv2.CC_STAT_WIDTH] / sx * k
            bh_mm = stats[i, cv2.CC_STAT_HEIGHT] / sy * k
            area_m2 = stats[i, cv2.CC_STAT_AREA] / (sx * sy) * k * k / 1e6
            ratio = stats[i, cv2.CC_STAT_AREA] / (stats[i, cv2.CC_STAT_WIDTH] * stats[i, cv2.CC_STAT_HEIGHT])
            if (B2_AREA[0] <= area_m2 <= B2_AREA[1] and B2_BBOX[0] <= bw_mm <= B2_BBOX[1]
                    and B2_BBOX[0] <= bh_mm <= B2_BBOX[1] and ratio > B2_RATIO):
                cnt += 1
        b2_counts[b["id"]] = cnt
    print("B2 по санузлам:", {bid: n for bid, n in b2_counts.items() if n})

    # Шаг 4: комбинация B1+B2, sanity
    audit = []
    for b in baths:
        b1_ids = [cd["id"] for cd in sel if cd["has_B1"] and cd["bathroom_id"] == b["id"]]
        n_b2 = b2_counts[b["id"]]
        n_blocks = len(b1_ids) + n_b2
        status = "OK" if n_blocks == 1 else ("MISSING" if n_blocks == 0 else "OVER")
        audit.append({"sanitary_id": b["id"], "area_m2": b["area_m2"], "n_B1": len(b1_ids),
                      "has_B1": bool(b1_ids), "n_B2": n_b2, "has_B2": bool(n_b2),
                      "status_B": status, "B1_ids": ",".join(b1_ids), "_room": b})
    n_ok = sum(1 for a in audit if a["status_B"] == "OK")
    missing = [a for a in audit if a["status_B"] == "MISSING"]
    over = [a for a in audit if a["status_B"] == "OVER"]
    print(f"bathrooms: OK={n_ok} MISSING={len(missing)} {[a['sanitary_id'] for a in missing]} "
          f"OVER={len(over)} {[(a['sanitary_id'], a['n_B1'], a['n_B2']) for a in over]}")

    # Шаг 5: визуализация
    colors = {"OK": (0, 170, 0), "MISSING": (220, 30, 30), "OVER": (230, 180, 0)}

    def bath_overlay(subset):
        ov = Image.new("RGBA", img_page.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        for a in subset:
            col = colors[a["status_B"]]
            dr.polygon([(pxx * sx, pyy * sy) for pxx, pyy in a["_room"]["polygon"]],
                       fill=col + (70,), outline=col + (255,), width=4)
        return ov

    # 12: 13 has_black_fill + обводка
    img = img_page.copy()
    dr = ImageDraw.Draw(img)
    for b in baths:
        dr.polygon([(pxx * sx, pyy * sy) for pxx, pyy in b["polygon"]], outline=(140, 140, 140), width=3)
    for i, cd in enumerate(sel, 1):
        bx0, by0, bx1, by1 = cd["bbox"]
        ox0, oy0, ox1, oy1 = cd["obvodka"]
        dr.rectangle([ox0 * sx, oy0 * sy, ox1 * sx, oy1 * sy], outline=(255, 0, 0), width=4)
        dr.rectangle([bx0 * sx, by0 * sy, bx1 * sx, by1 * sy], outline=(0, 80, 255), width=3)
        dr.text((ox0 * sx + 4, oy0 * sy - 34), f"{i} {cd['id']}", fill=(0, 80, 255), font=f_small)
    dr.text((20, 20), f"12 has_black_fill (n={len(sel)}): синий=bbox A, красный=обводка+360мм",
            fill=(0, 80, 255), font=f_big)
    img.save(OUT_REVIEW / "12_has_black_fill_13.png")

    # 13: аудит B
    img = img_page.copy()
    img.paste(Image.alpha_composite(img.convert("RGBA"), bath_overlay(audit)).convert("RGB"), (0, 0))
    dr = ImageDraw.Draw(img)
    for a in audit:
        cx, cy = a["_room"]["pole"][0] * sx, a["_room"]["pole"][1] * sy
        dr.text((cx - 30, cy - 16), f"{a['sanitary_id']}\n{a['status_B']}", fill=colors[a["status_B"]], font=f_small)
    dr.text((20, 20), f"13 bathrooms audit B: OK={n_ok} MISSING={len(missing)} OVER={len(over)}",
            fill=(0, 0, 0), font=f_big)
    img.save(OUT_REVIEW / "13_bathrooms_audit_B.png")

    # 14: zoom первых ≤4 из 13 (полный контраст)
    full = Image.open(OUT / "page.png").convert("RGB")
    tiles = []
    for cd in sel[:4]:
        bx0, by0, bx1, by1 = cd["bbox"]
        ox0, oy0, ox1, oy1 = cd["obvodka"]
        pad = 40
        cx0, cy0 = max(ox0 - pad, 0), max(oy0 - pad, 0)
        crop = full.crop((round(cx0 * sx), round(cy0 * sy),
                          round(min(ox1 + pad, page_w) * sx), round(min(oy1 + pad, page_h) * sy)))
        d2 = ImageDraw.Draw(crop)
        d2.rectangle([(bx0 - cx0) * sx, (by0 - cy0) * sy, (bx1 - cx0) * sx, (by1 - cy0) * sy],
                     outline=(0, 80, 255), width=4)
        d2.rectangle([(ox0 - cx0) * sx, (oy0 - cy0) * sy, (ox1 - cx0) * sx, (oy1 - cy0) * sy],
                     outline=(255, 0, 0), width=4)
        title = f"{cd['id']} bath={cd['bathroom_id']} iou_obvod={cd['iou_obvod']} B1={cd['has_B1']}"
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
        zoom.save(OUT_REVIEW / "14_black_zoom_13.png")
    else:
        d2 = ImageDraw.Draw(full)
        d2.text((40, 40), "14 zoom: has_black_fill=0", fill=(200, 30, 30), font=f_big)
        full.save(OUT_REVIEW / "14_black_zoom_13.png")

    # 15: только MISSING
    img = img_page.copy()
    img.paste(Image.alpha_composite(img.convert("RGBA"), bath_overlay(missing)).convert("RGB"), (0, 0))
    dr = ImageDraw.Draw(img)
    for a in missing:
        cx, cy = a["_room"]["pole"][0] * sx, a["_room"]["pole"][1] * sy
        dr.text((cx - 30, cy - 16), f"{a['sanitary_id']} B1={a['n_B1']} B2={a['n_B2']}",
                fill=(220, 30, 30), font=f_small)
    dr.text((20, 20), f"15 MISSING (B) (n={len(missing)})", fill=(220, 30, 30), font=f_big)
    img.save(OUT_REVIEW / "15_missing_B.png")

    # Шаг 6: CSV
    with open(OUT_REVIEW / "B1_13.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "bathroom_id", "x_pt", "y_pt", "area_m2", "iou_obvod", "has_B1"])
        for cd in sel:
            w.writerow([cd["id"], cd["bathroom_id"], cd["center"][0], cd["center"][1],
                        cd["area_m2"], cd["iou_obvod"], cd["has_B1"]])
    with open(OUT_REVIEW / "bathrooms_audit_B.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["sanitary_id", "area_m2", "n_B1", "has_B1", "n_B2",
                                          "has_B2", "status_B", "B1_ids"])
        w.writeheader()
        for a in audit:
            w.writerow({kk: a[kk] for kk in w.fieldnames})
    print(f"saved {OUT_REVIEW}/12–15 PNG + B1_13.csv ({len(sel)}) + bathrooms_audit_B.csv (18)")


if __name__ == "__main__":
    main()
