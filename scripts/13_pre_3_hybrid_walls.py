"""TASK 13-pre-3: гибридная классификация стен — 3 сигнала, 2-of-3 voting.

Диагностика БЕЗ изменений pipeline (soft mode): на каждую стену walls_v1.0
(фактически 1268 после D1-удалений 14-bis; TASK называет 1271 — гейт по факту)
считаем: A=linewidth source lines (thick>=0.48), B=fill rect/curve в bbox±10pt,
C=hatch (5+ коротких объектов в bbox±5pt). Голосование: count>=2 → confirmed.
Вход: input/sheet.pdf, out/walls_v1.0.json, out/page.png.
Выход: out/walls_hybrid/ — 36–41 PNG + walls_1271_confidence.csv + walls_1271_summary.csv.
Запуск: python3 scripts/13_pre_3_hybrid_walls.py
"""
import bisect
import csv
import math
from collections import Counter, defaultdict

import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

OUT_DIR = OUT / "walls_hybrid"
LW_THICK = 0.48
FILL_TOL_PT = 10.0
HATCH_MARGIN_PT = 5.0
HATCH_MIN = 5
CELL_PT = 50.0


def get_fonts():
    try:
        return (ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 52),
                ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 26))
    except OSError:
        d = ImageFont.load_default()
        return d, d


def extract_objects(page):
    lines = [{"x0": l["x0"], "y0": l["top"], "x1": l["x1"], "y1": l["bottom"],
              "lw": l.get("linewidth") or 0.1,
              "length": math.hypot(l["x1"] - l["x0"], l["bottom"] - l["top"])}
             for l in page.lines]
    rects = [{"x0": r["x0"], "y0": r["top"], "x1": r["x1"], "y1": r["bottom"],
              "fill": bool(r.get("fill"))} for r in page.rects]
    curves = []
    for c in page.curves:
        pts = c.get("pts") or []
        if not pts:
            continue
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        curves.append({"x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys),
                       "fill": bool(c.get("fill")), "n_points": len(pts)})
    return lines, rects, curves


def wall_bbox(w, k):
    half = w["mm"] / k / 2
    if w["orient"] == "v":
        return (w["c"] - half, w["a"], w["c"] + half, w["b"])
    return (w["a"], w["c"] - half, w["b"], w["c"] + half)


def bbox_intersect(b1, b2, tol=0):
    x0 = max(b1[0] - tol, b2[0])
    y0 = max(b1[1] - tol, b2[1])
    x1 = min(b1[2] + tol, b2[2])
    y1 = min(b1[3] + tol, b2[3])
    return x1 > x0 and y1 > y0


class LineIndex:
    """Осевые линии по позиции для сигнала A (bisect по tol-окну)."""

    def __init__(self, lines, k_pt):
        self.k_pt = k_pt
        self.v = sorted((l for l in lines if abs(l["x1"] - l["x0"]) <= 0.4), key=lambda l: l["x0"])
        self.h = sorted((l for l in lines if abs(l["y1"] - l["y0"]) <= 0.4), key=lambda l: l["y0"])
        self.v_pos = [l["x0"] for l in self.v]
        self.h_pos = [l["y0"] for l in self.h]

    def source_lws(self, w, tol):
        pool, positions = (self.v, self.v_pos) if w["orient"] == "v" else (self.h, self.h_pos)
        half = w["mm"] / 2 * self.k_pt
        lws = []
        for edge in (w["c"] - half, w["c"] + half):
            lo = bisect.bisect_left(positions, edge - tol)
            hi = bisect.bisect_right(positions, edge + tol)
            for ln in pool[lo:hi]:
                s0, s1 = (ln["y0"], ln["y1"]) if w["orient"] == "v" else (ln["x0"], ln["x1"])
                if max(s0, w["a"]) < min(s1, w["b"]):
                    lws.append(ln["lw"])
        return lws


def center_grid(points):
    grid = defaultdict(list)
    for x, y in points:
        grid[(int(x // CELL_PT), int(y // CELL_PT))].append((x, y))
    return grid


def count_in_bbox(grid, wb, margin):
    x0, y0, x1, y1 = wb[0] - margin, wb[1] - margin, wb[2] + margin, wb[3] + margin
    pts, n = [], 0
    for ix in range(int(x0 // CELL_PT), int(x1 // CELL_PT) + 1):
        for iy in range(int(y0 // CELL_PT), int(y1 // CELL_PT) + 1):
            for x, y in grid.get((ix, iy), ()):
                if x0 <= x <= x1 and y0 <= y <= y1:
                    n += 1
                    pts.append((x, y))
    return n, pts


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    c = cfg()
    k = mm_per_pt(c)
    tol = c["walls"]["tolerance_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    page_w, page_h = page.width, page.height
    lines, rects, curves = extract_objects(page)
    print(f"lines={len(lines)}, rects={len(rects)}, curves={len(curves)}")

    walls = jload("walls_v1.0.json")
    total = len(walls)
    print(f"walls_v1.0 total={total}")

    idx = LineIndex(lines, 1.0 / k)
    fill_rects = [r for r in rects if r["fill"]]
    fill_curves = [cu for cu in curves if cu["fill"]]
    hatch_pts = [( (l["x0"] + l["x1"]) / 2, (l["y0"] + l["y1"]) / 2) for l in lines if l["length"] <= 30]
    hatch_pts += [((cu["x0"] + cu["x1"]) / 2, (cu["y0"] + cu["y1"]) / 2) for cu in curves if cu["n_points"] <= 20]
    hgrid = center_grid(hatch_pts)

    rows = []
    for w in walls:
        wb = wall_bbox(w, k)
        # Сигнал A — linewidth source lines у граней c±half
        lws = idx.source_lws(w, tol)
        a_cat = "unknown" if not lws else ("thick" if max(lws) >= LW_THICK else "thin")
        # Сигнал B — fill
        b_sig = False
        b_src = "none"
        for r in fill_rects:
            if bbox_intersect(wb, (r["x0"], r["y0"], r["x1"], r["y1"]), tol=FILL_TOL_PT):
                b_sig, b_src = True, "rect"
                break
        if not b_sig:
            for cu in fill_curves:
                if bbox_intersect(wb, (cu["x0"], cu["y0"], cu["x1"], cu["y1"]), tol=FILL_TOL_PT):
                    b_sig, b_src = True, "curve"
                    break
        # Сигнал C — hatch
        hatch_count, pts = count_in_bbox(hgrid, wb, HATCH_MARGIN_PT)
        c_sig = hatch_count >= HATCH_MIN
        count = int(a_cat == "thick") + int(b_sig) + int(c_sig)
        rows.append({**{kk: w[kk] for kk in ("id", "orient", "c", "mm", "a", "b")},
                     "A": a_cat, "source_lws": ";".join(f"{v:g}" for v in lws),
                     "B": b_sig, "fill_source": b_src, "C": c_sig, "hatch_count": hatch_count,
                     "count": count, "confidence": "confirmed" if count >= 2 else "suspect",
                     "why": f"A={a_cat},B={b_sig},C={c_sig} count={count}",
                     "_wb": wb, "_hatch_pts": pts})

    n_conf = sum(1 for r in rows if r["confidence"] == "confirmed")
    n_susp = total - n_conf
    dist = Counter((r["A"] == "thick", r["B"], r["C"]) for r in rows)
    a_dist = Counter(r["A"] for r in rows)
    by_mm = {}
    for mm in sorted({r["mm"] for r in rows}):
        sub = [r for r in rows if r["mm"] == mm]
        by_mm[mm] = {"confirmed": sum(1 for r in sub if r["confidence"] == "confirmed"),
                     "suspect": sum(1 for r in sub if r["confidence"] == "suspect")}
    print(f"A: {dict(a_dist)}")
    print(f"B True={sum(r['B'] for r in rows)} C True={sum(r['C'] for r in rows)}")
    print(f"confirmed={n_conf} ({n_conf / total:.1%}) suspect={n_susp} ({n_susp / total:.1%})")
    print("distribution (A_thick,B,C):", dict(dist.most_common()))
    print("by_mm:", by_mm)
    print(f"GateV2b confirmed>=70%: {n_conf / total >= 0.7}; total=={total}: {n_conf + n_susp == total}")

    with open(OUT_DIR / "walls_1271_confidence.csv", "w", newline="", encoding="utf-8") as f:
        fields = ["id", "orient", "c", "mm", "a", "b", "A", "source_lws", "B", "fill_source",
                  "C", "hatch_count", "count", "confidence", "why"]
        wtr = csv.DictWriter(f, fieldnames=fields)
        wtr.writeheader()
        for r in rows:
            wtr.writerow({kk: r[kk] for kk in fields})
    with open(OUT_DIR / "walls_1271_summary.csv", "w", newline="", encoding="utf-8") as f:
        wtr = csv.writer(f)
        wtr.writerow(["metric", "value"])
        summary = [("total", total), ("confirmed", n_conf), ("suspect", n_susp),
                   ("confirmed_pct", round(n_conf / total, 4)),
                   ("A_thick", a_dist.get("thick", 0)), ("A_thin", a_dist.get("thin", 0)),
                   ("A_unknown", a_dist.get("unknown", 0)),
                   ("B_true", sum(r["B"] for r in rows)), ("C_true", sum(r["C"] for r in rows))]
        for mm, v in by_mm.items():
            summary += [(f"by_mm_{mm}_confirmed", v["confirmed"]), (f"by_mm_{mm}_suspect", v["suspect"])]
        for (a_, b_, c_), n in sorted(dist.items()):
            summary.append((f"dist_A{a_}_B{b_}_C{c_}", n))
        wtr.writerows(summary)

    # Визуализация 36–41
    img_page = Image.open(OUT / "page.png").convert("RGB")
    bg = Image.blend(Image.new("RGB", img_page.size, (255, 255, 255)), img_page, 0.3)
    sx, sy = img_page.width / page_w, img_page.height / page_h
    f_big, f_font = get_fonts()

    def draw_walls(base, items, color, width):
        ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        for r in items:
            x0, y0, x1, y1 = r["_wb"]
            dr.rectangle([x0 * sx, y0 * sy, x1 * sx, y1 * sy], fill=color, width=width)
        return Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")

    def titled(img, text):
        ImageDraw.Draw(img).text((20, 20), text, fill=(255, 0, 0), font=f_big)
        return img

    conf = [r for r in rows if r["confidence"] == "confirmed"]
    susp = [r for r in rows if r["confidence"] == "suspect"]
    img = draw_walls(bg, rows, (150, 150, 150, 60), 1)
    img = draw_walls(img, conf, (0, 180, 0, 180), 2)
    titled(img, f"36 confirmed green (n={n_conf}) suspect gray (n={n_susp}) total={total}"
           ).save(OUT_DIR / "36_confirmed.png")
    titled(draw_walls(bg, susp, (255, 0, 0, 200), 2),
           f"37 suspect only red (n={n_susp})").save(OUT_DIR / "37_suspect.png")
    img = draw_walls(bg, rows, (0, 80, 255, 110), 1)
    img = draw_walls(img, conf, (0, 180, 0, 200), 2)
    titled(img, f"38 confirmed green (n={n_conf}) + walls_v1.0 blue (n={total})"
           ).save(OUT_DIR / "38_overlay_v1.png")
    ov = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    for r in fill_rects:
        dr.rectangle([r["x0"] * sx, r["y0"] * sy, r["x1"] * sx, r["y1"] * sy],
                     fill=(240, 200, 0, 90), outline=(240, 180, 0, 160), width=1)
    img = Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB")
    img = draw_walls(img, conf, (0, 160, 0, 180), 2)
    titled(img, f"39 fill rects yellow (n={len(fill_rects)}) + confirmed green (n={n_conf})"
           ).save(OUT_DIR / "39_fill_vs_walls.png")
    ov = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    for r in rows:
        if r["C"]:
            for x, y in r["_hatch_pts"]:
                dr.ellipse([x * sx - 3, y * sy - 3, x * sx + 3, y * sy + 3], fill=(255, 140, 0, 200))
    img = Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB")
    img = draw_walls(img, conf, (0, 160, 0, 180), 2)
    titled(img, f"40 hatch pts orange (C walls n={sum(r['C'] for r in rows)}) + confirmed green"
           ).save(OUT_DIR / "40_hatch_vs_walls.png")

    # 41: zoom 4 примеры (2 confirmed, 2 suspect — крупнейшие по длине)
    examples = (sorted(conf, key=lambda r: -(r["b"] - r["a"]))[:2]
                + sorted(susp, key=lambda r: -(r["b"] - r["a"]))[:2])
    full = Image.open(OUT / "page.png").convert("RGB")
    tiles = []
    for r in examples:
        x0, y0, x1, y1 = r["_wb"]
        pad = 50
        cx0, cy0 = max(x0 - pad, 0), max(y0 - pad, 0)
        crop = full.crop((round(cx0 * sx), round(cy0 * sy),
                          round(min(x1 + pad, page_w) * sx), round(min(y1 + pad, page_h) * sy)))
        d2 = ImageDraw.Draw(crop)
        col = (0, 180, 0) if r["confidence"] == "confirmed" else (255, 0, 0)
        d2.rectangle([( (x0-cx0)*sx, (y0-cy0)*sy), ((x1-cx0)*sx, (y1-cy0)*sy)], outline=col, width=5)
        title = f"{r['id']} {r['confidence']} mm={r['mm']} A={r['A']} B={r['B']} C={r['C']} hatch={r['hatch_count']}"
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
        zoom.save(OUT_DIR / "41_confidence_zoom.png")
    print(f"saved {OUT_DIR}/36-41 PNG + walls_1271_confidence.csv ({total}) + walls_1271_summary.csv")


if __name__ == "__main__":
    main()
