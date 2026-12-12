"""TASK 13-pre: классификация линий PDF (wall/dimension/text/hatch/symbol/unknown).

Диагностика БЕЗ изменений pipeline (s1-s11 не трогаем). Гипотеза: s1_walls строит
стены из пар любых линий; сначала классифицируем все примитивы page_004, потом
проверяем kind=vent пары из walls_v1.0: настоящие пары — обе source line = wall.

Вход: input/sheet.pdf (pdfplumber: page.lines/rects/curves + extract_words),
out/walls_v1.0.json (174 kind=vent), out/page.png (фон).
Выход: out/lines_classification/ — 24–29 PNG + lines_classified.csv + vents_174_categories.csv.

Правила (порядок важен): hatch (len<20, lw<0.3) → text (len<30, lw<0.3) →
dimension (lw<0.4, len>30, рядом текст <20pt или dashed) → wall (lw>=0.48, solid,
len>=50) → symbol (lw>=0.48, len<50) → unknown. Ключи pdfplumber: linewidth,
stroking_color, dash (в этом PDF dash=None у всех линий).
Запуск: python3 scripts/13_pre_classify.py
"""
import bisect
import csv
import math
from collections import Counter

import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

OUT_DIR = OUT / "lines_classification"
NEAR_TEXT_PT = 20.0
CELL_PT = 60.0
CATEGORIES = ("wall", "dimension", "text", "hatch", "symbol", "unknown")


def get_fonts():
    try:
        return (ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 52),
                ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 26))
    except OSError:
        d = ImageFont.load_default()
        return d, d


def word_grid(words):
    """Пространственный хэш bbox слов: ячейка CELL_PT, ключ (ix, iy)."""
    grid = {}
    for w in words:
        for ix in range(int(w["x0"] // CELL_PT), int(w["x1"] // CELL_PT) + 1):
            for iy in range(int(w["top"] // CELL_PT), int(w["bottom"] // CELL_PT) + 1):
                grid.setdefault((ix, iy), []).append((w["x0"], w["top"], w["x1"], w["bottom"]))
    return grid


def near_text(x0, y0, x1, y1, grid):
    """True, если bbox расширенный на NEAR_TEXT_PT пересекает bbox слова."""
    bx0, by0, bx1, by1 = x0 - NEAR_TEXT_PT, y0 - NEAR_TEXT_PT, x1 + NEAR_TEXT_PT, y1 + NEAR_TEXT_PT
    for ix in range(int(bx0 // CELL_PT), int(bx1 // CELL_PT) + 1):
        for iy in range(int(by0 // CELL_PT), int(by1 // CELL_PT) + 1):
            for wx0, wy0, wx1, wy1 in grid.get((ix, iy), ()):
                if wx0 <= bx1 and wx1 >= bx0 and wy0 <= by1 and wy1 >= by0:
                    return True
    return False


def classify_line(lw, length, dashed, has_text):
    if length < 20 and lw < 0.3:
        return "hatch"
    if length < 30 and lw < 0.3:
        return "text"
    if lw < 0.4 and length > 30 and (has_text or dashed):
        return "dimension"
    if lw >= 0.48 and not dashed and length >= 50:
        return "wall"
    if lw >= 0.48 and length < 50:
        return "symbol"
    return "unknown"


def draw_lines(base, lines, color, width, sx, sy):
    ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    for l in lines:
        dr.line([(l["x0"] * sx, l["top"] * sy), (l["x1"] * sx, l["bottom"] * sy)],
                fill=color, width=width)
    return Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    c = cfg()
    k = mm_per_pt(c)
    tol = c["walls"]["tolerance_pt"]
    min_ov = c["walls"]["min_overlap_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    page_w, page_h = page.width, page.height
    words = page.extract_words()
    grid = word_grid(words)
    print(f"lines={len(page.lines)} rects={len(page.rects)} curves={len(page.curves)} words={len(words)}")

    # Фон (page.png, как в 8d3_pre_D)
    img_page = Image.open(OUT / "page.png").convert("RGB")
    bg = Image.blend(Image.new("RGB", img_page.size, (255, 255, 255)), img_page, 0.3)
    sx, sy = img_page.width / page_w, img_page.height / page_h
    f_big, _f_font = get_fonts()

    rows = []
    by_cat = {cat: [] for cat in CATEGORIES}
    for i, l in enumerate(page.lines):
        lw = l.get("linewidth") or 0.1
        length = math.hypot(l["x1"] - l["x0"], l["bottom"] - l["top"])
        dashed = bool(l.get("dash"))
        has_text = near_text(l["x0"], l["top"], l["x1"], l["bottom"], grid)
        cat = classify_line(lw, length, dashed, has_text)
        col = l.get("stroking_color")
        col_s = ",".join(str(v) for v in col) if isinstance(col, (tuple, list)) else str(col)
        row = {"id": i, "x0": l["x0"], "top": l["top"], "x1": l["x1"], "bottom": l["bottom"],
               "linewidth": lw, "length": round(length, 2), "stroking_color": col_s,
               "dash": str(l.get("dash")), "category": cat}
        rows.append(row)
        by_cat[cat].append(l)

    counts = Counter(r["category"] for r in rows)
    total = len(rows)
    for cat in CATEGORIES:
        print(f"{cat}: {counts.get(cat, 0)} ({counts.get(cat, 0) / total:.1%})")
    print(f"total lines = {total}")

    with open(OUT_DIR / "lines_classified.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "x0", "y0", "x1", "y1", "linewidth", "length", "color", "dash", "category"])
        for r in rows:
            w.writerow([r["id"], r["x0"], r["top"], r["x1"], r["bottom"], r["linewidth"],
                        r["length"], r["stroking_color"], r["dash"], r["category"]])

    # 174 kind=vent: source pair = 2 линии по c±mm/2 (s1 find_pairs), матчинг в page.lines
    cat_by_id = {r["id"]: r["category"] for r in rows}
    v_lines = sorted((r for r in rows if abs(r["x1"] - r["x0"]) < 0.4), key=lambda r: r["x0"])
    h_lines = sorted((r for r in rows if abs(r["bottom"] - r["top"]) < 0.4), key=lambda r: r["top"])
    v_pos = [r["x0"] for r in v_lines]
    h_pos = [r["top"] for r in h_lines]

    def best_on_side(pool, positions, target, a, b):
        lo, hi = bisect.bisect_left(positions, target - tol), bisect.bisect_right(positions, target + tol)
        best, best_key = None, None
        for r in pool[lo:hi]:
            s0, s1 = (r["top"], r["bottom"]) if pool is v_lines else (r["x0"], r["x1"])
            ov = min(s1, b) - max(s0, a)
            if ov < min_ov:
                continue
            key = (ov, -abs((r["x0"] if pool is v_lines else r["top"]) - target))
            if best_key is None or key > best_key:
                best, best_key = r, key
        return best

    vents = [w for w in jload("walls_v1.0.json") if w.get("kind") == "vent"]
    vent_rows = []
    distribution = Counter()
    n_real = 0
    for w in vents:
        half_pt = (w["mm"] / 2) * (1.0 / k)
        pool, positions = (v_lines, v_pos) if w["orient"] == "v" else (h_lines, h_pos)
        found = []
        for target in (w["c"] - half_pt, w["c"] + half_pt):
            r = best_on_side(pool, positions, target, w["a"], w["b"])
            found.append(r)
        cats = tuple(cat_by_id[r["id"]] if r else "not_found" for r in found)
        is_real = cats == ("wall", "wall")
        n_real += bool(is_real)
        distribution[tuple(sorted(cats))] += 1
        vent_rows.append({"vent_id": w["id"],
                          "line_a_id": found[0]["id"] if found[0] else "",
                          "line_a_category": cats[0],
                          "line_b_id": found[1]["id"] if found[1] else "",
                          "line_b_category": cats[1],
                          "is_real_pair": is_real})
    with open(OUT_DIR / "vents_174_categories.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(vent_rows[0]) if vent_rows else
                           ["vent_id", "line_a_id", "line_a_category", "line_b_id",
                            "line_b_category", "is_real_pair"])
        w.writeheader()
        w.writerows(vent_rows)
    print(f"vents={len(vents)} real_pairs={n_real} false_pairs={len(vents) - n_real}")
    print("distribution:", dict(distribution.most_common()))

    # 6 PNG
    def titled(img, text):
        dr = ImageDraw.Draw(img)
        dr.text((20, 20), text, fill=(255, 0, 0), font=f_big)
        return img

    img = draw_lines(bg, page.lines, (120, 120, 120, 70), 1, sx, sy)
    titled(img, f"24 all lines (n={total})").save(OUT_DIR / "24_all_lines.png")

    img = draw_lines(bg, by_cat["wall"], (0, 0, 0, 255), 2, sx, sy)
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    walls_all = jload("walls_v1.0.json")
    for w in walls_all:
        if w["orient"] == "v":
            seg = [(w["c"] * sx, w["a"] * sy), (w["c"] * sx, w["b"] * sy)]
        else:
            seg = [(w["a"] * sx, w["c"] * sy), (w["b"] * sx, w["c"] * sy)]
        dr.line(seg, fill=(0, 180, 0, 80), width=3)
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    titled(img, f"25 wall lines (n={counts.get('wall', 0)}) + walls_v1.0 green (n={len(walls_all)})"
           ).save(OUT_DIR / "25_wall_lines.png")

    img = draw_lines(bg, by_cat["dimension"], (0, 80, 255, 200), 1, sx, sy)
    titled(img, f"26 dimension lines (n={counts.get('dimension', 0)})").save(OUT_DIR / "26_dimension_lines.png")

    img = draw_lines(bg, by_cat["text"], (0, 160, 0, 200), 1, sx, sy)
    titled(img, f"27 text lines (n={counts.get('text', 0)})").save(OUT_DIR / "27_text_lines.png")

    img = draw_lines(bg, by_cat["hatch"], (240, 180, 0, 200), 1, sx, sy)
    titled(img, f"28 hatch lines (n={counts.get('hatch', 0)})").save(OUT_DIR / "28_hatch_lines.png")

    img = draw_lines(bg, by_cat["unknown"], (150, 150, 150, 160), 1, sx, sy)
    img = draw_lines(img, by_cat["symbol"], (255, 0, 0, 220), 2, sx, sy)
    titled(img, f"29 symbol red (n={counts.get('symbol', 0)}) + unknown gray (n={counts.get('unknown', 0)})"
           ).save(OUT_DIR / "29_symbol_unknown.png")
    print(f"saved {OUT_DIR}/24-29 PNG + lines_classified.csv ({total}) + vents_174_categories.csv ({len(vents)})")


if __name__ == "__main__":
    main()
