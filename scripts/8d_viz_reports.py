"""TASK 8d-viz-1: раздельные отчёты по 5 подходам поиска вентканалов (8d-1/8d-2).

НЕ пайплайн: диагностический генератор для ручного анализа архитектором.
Вход: out/vents_{A,B,C,D}.json + out/vents_8d2.json (или /tmp/), out/page.png.
Выход: out/vents_review/ — 7 PNG (00_base, 01_A, 02_B, 03_C, 04_D, 05_8d2, 06_overlap),
4 CSV (A_88, B_76, C_2, hints), index.html, REPORT.md. Воспроизводимо:
    python3 scripts/8d_viz_reports.py
"""
import csv
import json
from pathlib import Path

import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

OUT_REVIEW = OUT / "vents_review"
CSV_HEADERS = ["id", "x_pt", "y_pt", "area_m2", "bbox_w_mm", "bbox_h_mm",
               "nearest_bathroom_m", "nearest_bathroom_id", "axes", "why"]
AXIS_WORDS = {"33", "31", "А", "Б"}
FONT_BIG = FONT_SMALL = None


def load_json(name):
    """Загрузить out/<name> или /tmp/<name>. FileNotFoundError, если нет ни там, ни там."""
    for p in (OUT / name, Path("/tmp") / name):
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"{name} not found in out/ or /tmp/")


def get_fonts():
    try:
        return (ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 52),
                ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 30))
    except OSError:
        return ImageFont.load_default(), ImageFont.load_default()


def blended_bg(page_w, page_h):
    """page.png с alpha 0.3 на белом + масштабные коэффициенты pt->px."""
    img = Image.open(OUT / "page.png").convert("RGB")
    white = Image.new("RGB", img.size, (255, 255, 255))
    bg = Image.blend(white, img, 0.3)
    return bg, img.width / page_w, img.height / page_h


def draw_markers(markers, color, out_png, title, page_w, page_h):
    """PNG: план (alpha 0.3) + маркеры с номерами 1..N и выносками."""
    img, sx, sy = blended_bg(page_w, page_h)
    dr = ImageDraw.Draw(img)
    f_big, f_small = get_fonts()
    dr.text((20, 20), f"{title}  (n={len(markers)})", fill=color, font=f_big)
    for n, m in enumerate(markers, 1):
        cx, cy = m["x_pt"] * sx, m["y_pt"] * sy
        dr.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], outline=color, width=4)
        dr.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=color)
        lx, ly = cx + 16, cy - 34  # выноска: тонкая линия + номер
        dr.line([cx, cy, lx, ly], fill=color, width=2)
        dr.text((lx + 3, ly), str(n), fill=color, font=f_small)
    img.save(out_png)


def draw_empty(text, out_png, page_w, page_h):
    """PNG без кандидатов: план + крупный текст причины."""
    img, _, _ = blended_bg(page_w, page_h)
    dr = ImageDraw.Draw(img)
    f_big, _ = get_fonts()
    dr.text((40, 40), text, fill=(200, 30, 30), font=f_big)
    img.save(out_png)


def axis_words(page):
    return [w for w in page.extract_words() if w["text"].strip(".,") in AXIS_WORDS]


def compute_axes(x, y, axes):
    """Ближайшее слово-ось (33/31/А/Б) в пределах 1500 мм; иначе fallback x/y."""
    best = None
    for w in axes:
        cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
        d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
        if best is None or d < best[0]:
            best = (d, w["text"])
    if best and best[0] * mm_per_pt() <= 1500:
        return f"{best[1]}@{best[0] * mm_per_pt():.0f}мм"
    return f"x={x:.0f},y={y:.0f}"


def nearest_bath(x, y, baths):
    """(id, метры) ближайшего санузла по bbox-расстоянию."""
    best = (None, 1e18)
    for b in baths:
        bx0, by0, bx1, by1 = b["bbox"]
        dx, dy = max(bx0 - x, 0, x - bx1), max(by0 - y, 0, y - by1)
        d = (dx * dx + dy * dy) ** 0.5 * mm_per_pt() / 1000
        if d < best[1]:
            best = (b["id"], d)
    return best


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        w.writeheader()
        w.writerows(rows)


def features(cands, prefix, baths, axes, area_fn, why_fn):
    k = mm_per_pt()
    rows = []
    for i, cd in enumerate(cands, 1):
        bx0, by0, bx1, by1 = cd["bbox"]
        cx, cy = cd["center"]
        bath_id, bath_m = nearest_bath(cx, cy, baths)
        rows.append({
            "id": f"{prefix}-{i:03d}", "x_pt": round(cx, 1), "y_pt": round(cy, 1),
            "area_m2": round(area_fn(cd), 3),
            "bbox_w_mm": round((bx1 - bx0) * k), "bbox_h_mm": round((by1 - by0) * k),
            "nearest_bathroom_m": round(bath_m, 2), "nearest_bathroom_id": bath_id or "",
            "axes": compute_axes(cx, cy, axes), "why": why_fn(cd),
            "_center": cd["center"], "_bbox": cd["bbox"],
        })
    return rows


def dist_pt(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 * mm_per_pt()


def compute_hints(rows_a, rows_b, rows_c, vents):
    """H1: A у санузла <3м (A уже отфильтрован так в 8d-1). H2: пары A-B <2м (центр-центр).
    H3: A-C центр ≤200мм. H4: A с vent-стеной ≤1м. Координаты — в _center строк."""
    hints = []
    for r in rows_a:  # H1
        hints.append({"hint": "H1", "a_id": r["id"], "b_id": "", "c_id": "", "vent_id": "",
                      "dist_mm": round(r["nearest_bathroom_m"] * 1000),
                      "why": f"A у санузла {r['nearest_bathroom_id']} <3м"})
    for a in rows_a:  # H2
        for b in rows_b:
            d = dist_pt(a["_center"], b["_center"])
            if d <= 2000:
                hints.append({"hint": "H2", "a_id": a["id"], "b_id": b["id"], "c_id": "", "vent_id": "",
                              "dist_mm": round(d), "why": "A<->B центры <2м"})
    for a in rows_a:  # H3
        for c in rows_c:
            d = dist_pt(a["_center"], c["_center"])
            if d <= 200:
                hints.append({"hint": "H3", "a_id": a["id"], "b_id": "", "c_id": c["id"], "vent_id": "",
                              "dist_mm": round(d), "why": "A-C центры <=200мм (IoU proxy)"})
    vc = [(v["id"], (v["c"], (v["a"] + v["b"]) / 2) if v["orient"] == "v" else ((v["a"] + v["b"]) / 2, v["c"]))
          for v in vents]
    for a in rows_a:  # H4
        near = [(dist_pt(a["_center"], c), vid) for vid, c in vc]
        d, vid = min(near)
        if d <= 1000:
            hints.append({"hint": "H4", "a_id": a["id"], "b_id": "", "c_id": "", "vent_id": vid,
                          "dist_mm": round(d), "why": "A у vent-стены <=1м"})
    return hints


def draw_overlap(rows_a, rows_b, rows_c, hints, vents, out_png, page_w, page_h):
    """PNG только hints: H1 оранжевые точки, H2 жёлтые линии A-B, H3 красные кольца, H4 голубые кольца."""
    img, sx, sy = blended_bg(page_w, page_h)
    dr = ImageDraw.Draw(img)
    f_big, f_small = get_fonts()
    by_a = {r["id"]: r for r in rows_a}
    by_b = {r["id"]: r for r in rows_b}
    by_c = {r["id"]: r for r in rows_c}
    for r in rows_a:
        if r["nearest_bathroom_m"] < 3:
            cx, cy = r["_center"][0] * sx, r["_center"][1] * sy
            dr.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=(255, 127, 0))
    for h in hints:
        if h["hint"] == "H2":
            a, b = by_a[h["a_id"]]["_center"], by_b[h["b_id"]]["_center"]
            dr.line([a[0] * sx, a[1] * sy, b[0] * sx, b[1] * sy], fill=(230, 200, 0), width=3)
        elif h["hint"] == "H3":
            for key, mp in (("a_id", by_a), ("c_id", by_c)):
                cx, cy = mp[h[key]]["_center"][0] * sx, mp[h[key]]["_center"][1] * sy
                dr.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], outline=(255, 0, 0), width=5)
        elif h["hint"] == "H4":
            cx, cy = by_a[h["a_id"]]["_center"][0] * sx, by_a[h["a_id"]]["_center"][1] * sy
            dr.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], outline=(0, 180, 255), width=4)
    counts = {hh: sum(1 for x in hints if x["hint"] == hh) for hh in ("H1", "H2", "H3", "H4")}
    dr.text((20, 20), "Overlap + hints", fill=(200, 30, 30), font=f_big)
    legend = [f"H1 A@bath<3m: {counts['H1']} (orange dots)", f"H2 A-B<2m: {counts['H2']} (yellow)",
              f"H3 A-C<=200mm: {counts['H3']} (red)", f"H4 A@vent<=1m: {counts['H4']} (cyan)"]
    for i, line in enumerate(legend):
        dr.text((20, 90 + i * 38), line, fill=(0, 0, 0), font=f_small)
    img.save(out_png)
    return counts


def index_html(hint_counts):
    thumbs = ["00_base.png", "01_A_88.png", "02_B_76.png", "03_C_2.png",
              "04_D_0.png", "05_8d2_0.png", "06_overlap.png"]
    rows = "\n".join(
        f'<tr><td>{a}</td><td>{s}</td><td>{n}</td><td>{v}</td></tr>'
        for a, s, n, v in [
            ("A closed regions (raw 1px)", "analysis/vents_A.py", 88, "FAIL — 75/88 ≈0.1 м² ниши"),
            ("B filled curves 300–500мм", "analysis/vents_B.py", 76, "FAIL — символы оборудования"),
            ("C clustering vent pairs", "analysis/vents_C.py", 2, "FAIL — 146/159 синглтонов"),
            ("D text labels", "analysis/vents_D.py", 0, "FAIL — меток нет"),
            ("8d-2 closed 360mm boxes", "scripts/8d2_closed_boxes.py", 0, "FAIL — замкнутых областей нет"),
        ])
    hint_rows = "\n".join(
        f"<tr><td>{h}</td><td>{desc}</td><td>{hint_counts.get(h, '—')}</td></tr>"
        for h, desc in [("H1", "A у санузла <3м (оранжевые точки)"), ("H2", "A↔B центры <2м (жёлтые линии)"),
                        ("H3", "A↔C центры ≤200мм (красные кольца)"), ("H4", "A у vent-стены ≤1м (голубые кольца)"),
                        ("H5", "«Ряды A» — визуальный паттерн (01_A_88.png)"), ("H6", "«Парные A шаг 200мм» — визуально")])
    gallery = "\n".join(f'<figure><img src="{t}"><figcaption>{t}</figcaption></figure>' for t in thumbs)
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><title>Vent candidates review (8d-viz-1)</title>
<style>body{{font-family:sans-serif;margin:24px}}img{{max-width:100%}}table{{border-collapse:collapse;margin:16px 0}}
td,th{{border:1px solid #888;padding:6px 10px}}figure{{margin:12px 0}}</style></head>
<body>
<h1>Vent candidates review — TASK 8d-viz-1 (эталон ~22)</h1>
<p>Каждый подход отдельно. Полная таблица маркеров — в CSV (export ниже).</p>
<h2>Сводка подходов</h2>
<table><tr><th>Подход</th><th>Скрипт</th><th>Count</th><th>Вердикт 8d-1/8d-2</th></tr>{rows}</table>
<h2>Hints (multi-signal)</h2>
<table><tr><th>Hint</th><th>Описание</th><th>Count</th></tr>{hint_rows}</table>
<h2>PNG</h2>{gallery}
<h2>Export (CSV)</h2>
<ul><li><a href="A_88.csv">A_88.csv</a> (88)</li><li><a href="B_76.csv">B_76.csv</a> (76)</li>
<li><a href="C_2.csv">C_2.csv</a> (2)</li><li><a href="hints.csv">hints.csv</a> (H1–H4)</li>
<li><a href="REPORT.md">REPORT.md</a></li></ul>
</body></html>"""


def report_md(hint_counts):
    return f"""# Vent candidates review — TASK 8d-viz-1 (page_004, эталон ~22)

## Подходы (отдельно, без каши)
![00 base](00_base.png)
![01 A](01_A_88.png)
![02 B](02_B_76.png)
![03 C](03_C_2.png)
![04 D](04_D_0.png)
![05 8d2](05_8d2_0.png)
![06 overlap](06_overlap.png)

| Подход | Count | Вердикт |
|---|---|---|
| A closed regions (raw 1px) | 88 | FAIL — 75/88 ≈0.1 м² (ниши/глифы) |
| B filled curves 300–500мм | 76 | FAIL — символы оборудования |
| C clustering vent pairs | 2 | FAIL — 146/159 синглтонов |
| D text labels | 0 | FAIL — единственное «В» вне plan_area |
| 8d-2 closed 360mm boxes | 0 | FAIL — mask==0 одна компонента |

Полные таблицы маркеров (№, id, x_pt, y_pt, area, bbox_mm, nearest_bathroom, axes):
A_88.csv (88), B_76.csv (76), C_2.csv (2).

## Гипотезы H1–H6 (смотреть 06_overlap.png и 01_A_88.png)
- H1 A у санузла <3м: {hint_counts.get('H1', 0)} (по построению A уже отфильтрован так)
- H2 A↔B центры <2м: {hint_counts.get('H2', 0)} пар
- H3 A↔C центры ≤200мм: {hint_counts.get('H3', 0)}
- H4 A у vent-стены ≤1м: {hint_counts.get('H4', 0)}
- H5 «Ряды A» — проверить визуально на 01_A_88.png
- H6 «Парные A с шагом 200мм» — проверить визуально на 01_A_88.png

## Вывод
Если H1/H2/H4 или визуальные паттерны H5/H6 дадут ~22 осмысленных кандидатов —
это гипотеза для TASK 8d-3. Иначе — 8c (SPA human-in-loop на кандидатах A).
"""


def main():
    OUT_REVIEW.mkdir(parents=True, exist_ok=True)
    c = cfg()
    page = pdfplumber.open(pdf_path(c)).pages[0]
    page_w, page_h = page.width, page.height
    axes = axis_words(page)
    baths = [r for r in jload("rooms_typed.json") if r["type"] == "Санузел"]
    vents = [w for w in jload("walls_v1.0.json") if w["kind"] == "vent"]

    data_a, data_b = load_json("vents_A.json"), load_json("vents_B.json")
    data_c, data_d = load_json("vents_C.json"), load_json("vents_D.json")
    data_8d2 = load_json("vents_8d2.json")

    rows_a = features(data_a["candidates"], "A", baths, axes,
                      lambda cd: cd["area_m2"],
                      lambda cd: f"closed region {cd['area_m2']} м², bath {cd['dist_bath_mm']}мм")
    rows_b = features(data_b["candidates"], "B", baths, axes,
                      lambda cd: cd["w_mm"] * cd["h_mm"] / 1e6,
                      lambda cd: f"filled curve {cd['w_mm']}x{cd['h_mm']}мм, sides={cd['sides']}")
    k = mm_per_pt()
    rows_c = features(data_c["candidates"], "C", baths, axes,
                      lambda cd: (cd["bbox"][2] - cd["bbox"][0]) * (cd["bbox"][3] - cd["bbox"][1]) * k * k / 1e6,
                      lambda cd: f"cluster size={cd['size']} members={','.join(cd['members'])}")

    # 00_base: план + сетка осей + масштаб 1000 мм
    img, sx, sy = blended_bg(page_w, page_h)
    dr = ImageDraw.Draw(img)
    f_big, f_small = get_fonts()
    for w in axes:
        cx, cy = (w["x0"] + w["x1"]) / 2 * sx, (w["top"] + w["bottom"]) / 2 * sy
        dr.line([cx, 0, cx, img.height], fill=(255, 100, 100), width=2)
        dr.line([0, cy, img.width, cy], fill=(255, 100, 100), width=2)
        dr.text((cx + 6, cy + 6), w["text"], fill=(200, 0, 0), font=f_small)
    bar_px = 1000 / k * sx
    dr.line([40, img.height - 50, 40 + bar_px, img.height - 50], fill=(0, 0, 0), width=6)
    dr.text((40, img.height - 95), "1000 мм", fill=(0, 0, 0), font=f_small)
    dr.text((20, 20), "00 base: план + оси (33/31/А/Б) + масштаб", fill=(0, 0, 0), font=f_big)
    img.save(OUT_REVIEW / "00_base.png")

    draw_markers(rows_a, (0, 80, 255), OUT_REVIEW / "01_A_88.png", "A closed regions", page_w, page_h)
    draw_markers(rows_b, (0, 150, 0), OUT_REVIEW / "02_B_76.png", "B filled curves", page_w, page_h)
    draw_markers(rows_c, (160, 0, 200), OUT_REVIEW / "03_C_2.png", "C clusters", page_w, page_h)
    draw_empty("04 D text labels: 0 candidates (нет меток в плане)", OUT_REVIEW / "04_D_0.png", page_w, page_h)
    draw_empty("05 8d-2 closed boxes: 0 candidates (нет замкнутых областей)", OUT_REVIEW / "05_8d2_0.png", page_w, page_h)

    hints = compute_hints(rows_a, rows_b, rows_c, vents)
    hint_counts = draw_overlap(rows_a, rows_b, rows_c, hints, vents,
                               OUT_REVIEW / "06_overlap.png", page_w, page_h)

    def strip(rows):
        return [{h: r[h] for h in CSV_HEADERS} for r in rows]

    write_csv(OUT_REVIEW / "A_88.csv", strip(rows_a))
    write_csv(OUT_REVIEW / "B_76.csv", strip(rows_b))
    write_csv(OUT_REVIEW / "C_2.csv", strip(rows_c))
    with open(OUT_REVIEW / "hints.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["hint", "a_id", "b_id", "c_id", "vent_id", "dist_mm", "why"])
        w.writeheader()
        w.writerows(hints)
    (OUT_REVIEW / "index.html").write_text(index_html(hint_counts), encoding="utf-8")
    (OUT_REVIEW / "REPORT.md").write_text(report_md(hint_counts), encoding="utf-8")
    print(f"A={len(rows_a)} B={len(rows_b)} C={len(rows_c)} D={data_d['count']} "
          f"8d2={len(data_8d2['candidates'])}")
    print("hints:", hint_counts)
    print(f"saved {OUT_REVIEW} (7 PNG + 4 CSV + index.html + REPORT.md)")


if __name__ == "__main__":
    main()
