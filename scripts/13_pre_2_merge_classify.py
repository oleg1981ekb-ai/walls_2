"""TASK 13-pre-2: склейка коллинеарных мазков → классификация merged-линий по linewidth.

Диагностика БЕЗ изменений pipeline (s1-s11 не трогаем). 13-pre провалился из-за
классификации сырых мазков по длине (wall=1%). Здесь: strokes → merge collinear
(overlap/gap<2pt, как s1 merge_pairs по интервалу) → cat по majority linewidth
source strokes → гейты V2 (M_thick покрывает walls_v1.0) и V3 (vent pairs thick+thick).

Отступления от псевдокода TASK (измерены/вынуждены): (1) h-ориентация — интервал
по x0..x1, pos=top (конвенция s1, не top..bottom); (2) диагонали исключены из merge
(считаются в strokes, печатаются отдельно); (3) только page.lines (rects/curves s1
не берём — как в TASK Шаг 1).
Вход: input/sheet.pdf, out/walls_v1.0.json (1268), out/walls_v0.json (174 vent), out/page.png.
Выход: out/lines_merged/ — 30–35 PNG + merged_lines.csv + vents_174_merged.csv.
Запуск: python3 scripts/13_pre_2_merge_classify.py
"""
import bisect
import csv
from collections import Counter, defaultdict

import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

OUT_DIR = OUT / "lines_merged"
GAP_PT = 2.0
MATCH_TOL_PT = 2.0
COVER_FRAC = 0.8


def get_fonts():
    try:
        return (ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 52),
                ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 26))
    except OSError:
        d = ImageFont.load_default()
        return d, d


def stroke_category(lw):
    if lw >= 0.48:
        return "thick"
    if lw >= 0.40:
        return "medium"
    return "thin"


def seg(orient, pos, a, b):
    return [(pos, a), (pos, b)] if orient == "v" else [(a, pos), (b, pos)]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    c = cfg()
    k = mm_per_pt(c)
    page = pdfplumber.open(pdf_path(c)).pages[0]
    page_w, page_h = page.width, page.height

    # Шаг 1–2: strokes из page.lines + категория по linewidth
    strokes = []
    for l in page.lines:
        lw = l.get("linewidth") or 0.1
        is_v = abs(l["x1"] - l["x0"]) < 0.4
        is_h = abs(l["bottom"] - l["top"]) < 0.4
        orient = "v" if is_v else ("h" if is_h else "diag")
        if orient == "v":
            pos, a, b = l["x0"], min(l["top"], l["bottom"]), max(l["top"], l["bottom"])
        elif orient == "h":
            pos, a, b = l["top"], min(l["x0"], l["x1"]), max(l["x0"], l["x1"])
        else:
            pos, a, b = l["top"], min(l["top"], l["bottom"]), max(l["top"], l["bottom"])
        strokes.append({"orient": orient, "pos": round(pos, 2), "a": a, "b": b,
                        "linewidth": lw, "cat": stroke_category(lw)})
    total_strokes = len(strokes)
    sc = Counter(s["cat"] for s in strokes)
    n_diag = sum(1 for s in strokes if s["orient"] == "diag")
    print(f"total_strokes={total_strokes} thick={sc.get('thick', 0)} medium={sc.get('medium', 0)} "
          f"thin={sc.get('thin', 0)} diag={n_diag} thick%={sc.get('thick', 0) / total_strokes:.1%}")

    # Шаг 3: склейка коллинеарных интервалов (overlap или gap<2pt), группа по round(pos)
    groups = defaultdict(list)
    for s in strokes:
        if s["orient"] in ("v", "h"):
            groups[(s["orient"], round(s["pos"]))].append(s)
    merged = []
    for (orient, pos), items in sorted(groups.items()):
        items.sort(key=lambda s: s["a"])
        cur = {"a": items[0]["a"], "b": items[0]["b"], "max_lw": items[0]["linewidth"],
               "src_count": 1, "n_thick": int(items[0]["cat"] == "thick"),
               "n_medium": int(items[0]["cat"] == "medium")}
        for s in items[1:]:
            if s["a"] <= cur["b"] + GAP_PT:
                cur["b"] = max(cur["b"], s["b"])
                cur["src_count"] += 1
                cur["n_thick"] += int(s["cat"] == "thick")
                cur["n_medium"] += int(s["cat"] == "medium")
                cur["max_lw"] = max(cur["max_lw"], s["linewidth"])
            else:
                merged.append({"orient": orient, "pos": pos, **cur})
                cur = {"a": s["a"], "b": s["b"], "max_lw": s["linewidth"], "src_count": 1,
                       "n_thick": int(s["cat"] == "thick"), "n_medium": int(s["cat"] == "medium")}
        merged.append({"orient": orient, "pos": pos, **cur})
    for m in merged:
        n = m["src_count"]
        m["cat"] = "thick" if m["n_thick"] / n >= 0.5 else ("medium" if m["n_medium"] / n >= 0.5 else "thin")
    for i, m in enumerate(merged):
        m["id"] = i
    mc = Counter(m["cat"] for m in merged)
    thick_len = sum(m["b"] - m["a"] for m in merged if m["cat"] == "thick")
    print(f"merged_total={len(merged)} thick={mc.get('thick', 0)} medium={mc.get('medium', 0)} "
          f"thin={mc.get('thin', 0)} thick_total_length_pt={thick_len:.0f}")

    with open(OUT_DIR / "merged_lines.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "orient", "pos", "a", "b", "cat", "max_lw", "src_count"])
        for m in merged:
            w.writerow([m["id"], m["orient"], m["pos"], m["a"], m["b"], m["cat"], m["max_lw"], m["src_count"]])

    # Индекс merged по orient+pos для матчинга V2/V3
    by_orient = {"v": sorted((m for m in merged if m["orient"] == "v"), key=lambda m: m["pos"]),
                 "h": sorted((m for m in merged if m["orient"] == "h"), key=lambda m: m["pos"])}
    pos_index = {o: [m["pos"] for m in lst] for o, lst in by_orient.items()}

    def find_merged(orient, target_pos, a, b, thick_only=False):
        pool, positions = by_orient[orient], pos_index[orient]
        lo = bisect.bisect_left(positions, target_pos - MATCH_TOL_PT)
        hi = bisect.bisect_right(positions, target_pos + MATCH_TOL_PT)
        best, best_ov = None, 0.0
        span = max(b - a, 1e-9)
        for m in pool[lo:hi]:
            if thick_only and m["cat"] != "thick":
                continue
            ov = min(m["b"], b) - max(m["a"], a)
            if ov / span >= COVER_FRAC and ov > best_ov:
                best, best_ov = m, ov
        return best

    # Шаг 5 / V2: M_thick покрывает walls_v1.0?
    walls_v1 = jload("walls_v1.0.json")
    n_matched = 0
    for w in walls_v1:
        if find_merged(w["orient"], w["c"], w["a"], w["b"], thick_only=True):
            n_matched += 1
    v2 = n_matched / len(walls_v1) if walls_v1 else 0.0
    print(f"V2: count_matched={n_matched}/{len(walls_v1)} = {v2:.1%} (>=80%? {v2 >= 0.8})")

    # Шаг 6 / V3: 174 vent из walls_v0, пары по c ± mm/2
    vents = [w for w in jload("walls_v0.json") if w.get("kind") == "vent"]
    vent_rows, distribution, n_real = [], Counter(), 0
    for w in vents:
        half_pt = (w["mm"] / 2) * (1.0 / k)
        found = [find_merged(w["orient"], w["c"] - half_pt, w["a"], w["b"]),
                 find_merged(w["orient"], w["c"] + half_pt, w["a"], w["b"])]
        cats = tuple(m["cat"] if m else "not_found" for m in found)
        is_real = cats == ("thick", "thick")
        n_real += bool(is_real)
        distribution[tuple(sorted(cats))] += 1
        vent_rows.append({"vent_id": w["id"],
                          "merged_a_id": found[0]["id"] if found[0] else "",
                          "merged_a_cat": cats[0],
                          "merged_b_id": found[1]["id"] if found[1] else "",
                          "merged_b_cat": cats[1],
                          "is_real": is_real})
    with open(OUT_DIR / "vents_174_merged.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["vent_id", "merged_a_id", "merged_a_cat",
                                           "merged_b_id", "merged_b_cat", "is_real"])
        w.writeheader()
        w.writerows(vent_rows)
    print(f"V3: vents={len(vents)} real_pairs={n_real} false_pairs={len(vents) - n_real} (>=15? {n_real >= 15})")
    print("distribution:", dict(distribution.most_common()))

    # Шаг 7: визуализация 30–35
    img_page = Image.open(OUT / "page.png").convert("RGB")
    bg = Image.blend(Image.new("RGB", img_page.size, (255, 255, 255)), img_page, 0.3)
    sx, sy = img_page.width / page_w, img_page.height / page_h
    f_big, _f = get_fonts()

    def draw(base, items, color, width):
        ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        for m in items:
            (x0, y0), (x1, y1) = seg(m["orient"], m["pos"], m["a"], m["b"])
            dr.line([(x0 * sx, y0 * sy), (x1 * sx, y1 * sy)], fill=color, width=width)
        return Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")

    def titled(img, text):
        ImageDraw.Draw(img).text((20, 20), text, fill=(255, 0, 0), font=f_big)
        return img

    def walls_overlay(base, color=(0, 180, 0, 80), width=3):
        ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        for w in walls_v1:
            (x0, y0), (x1, y1) = seg(w["orient"], w["c"], w["a"], w["b"])
            dr.line([(x0 * sx, y0 * sy), (x1 * sx, y1 * sy)], fill=color, width=width)
        return Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")

    by_cat = {cat: [m for m in merged if m["cat"] == cat] for cat in ("thick", "medium", "thin")}
    titled(draw(bg, merged, (130, 130, 130, 80), 1),
           f"30 merged all (n={len(merged)})").save(OUT_DIR / "30_merged_all.png")
    img = walls_overlay(draw(bg, by_cat["thick"], (0, 0, 0, 255), 2))
    titled(img, f"31 merged thick (n={mc.get('thick', 0)}) + walls_v1.0 green (n={len(walls_v1)})"
           ).save(OUT_DIR / "31_merged_wall.png")
    titled(draw(bg, by_cat["thin"], (0, 80, 255, 160), 1),
           f"32 merged thin (n={mc.get('thin', 0)})").save(OUT_DIR / "32_merged_thin.png")
    titled(draw(bg, by_cat["medium"], (240, 180, 0, 200), 1),
           f"33 merged medium (n={mc.get('medium', 0)})").save(OUT_DIR / "33_merged_medium.png")
    img = walls_overlay(draw(bg, by_cat["thick"], (255, 0, 0, 200), 2))
    titled(img, f"34 thick red (n={mc.get('thick', 0)}) vs walls_v1.0 green (n={len(walls_v1)}), V2={v2:.0%}"
           ).save(OUT_DIR / "34_thick_vs_v1.png")
    img = bg.copy()
    vent_by_id = {w["id"]: w for w in vents}
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    for r in vent_rows:
        w = vent_by_id[r["vent_id"]]
        (x0, y0), (x1, y1) = seg(w["orient"], w["c"], w["a"], w["b"])
        col = (0, 180, 0, 200) if r["is_real"] else (255, 0, 0, 160)
        dr.line([(x0 * sx, y0 * sy), (x1 * sx, y1 * sy)], fill=col, width=3)
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    titled(img, f"35 vent pairs: real={n_real} green, false={len(vents) - n_real} red (n={len(vents)})"
           ).save(OUT_DIR / "35_vent_pairs.png")
    print(f"saved {OUT_DIR}/30-35 PNG + merged_lines.csv ({len(merged)}) + vents_174_merged.csv ({len(vents)})")


if __name__ == "__main__":
    main()
