"""TASK 15-pre: диагностика паттернов штриховки несущих стен (кластеризация).

Диагностика БЕЗ изменений production. Для каждой стены walls_v1.0 (1268) собираем
5 признаков штриховки внутри wall bbox±5pt по объектам lines + curves(fill=False):
angle_mean/std (циркулярно, mod 180°), spacing_mean (мм, по параллельной группе),
density (объектов/мм²), lw_mean. Стены с <3 объектами — pattern "none".
Кластеризация: DBSCAN (eps=0.5, min_samples=3) на стандартизованных признаках,
реализация своя на numpy (sklearn в окружении нет).
Легенда: поиск «Условные обозначения»/материалов в extract_words → crop + legend.txt.
Вход: input/sheet.pdf, out/walls_v1.0.json, out/page.png.
Выход: out/walls_hybrid/ — 42–48 PNG + walls_1268_hatch_features.csv + clusters_summary.csv + legend.txt.
Запуск: python3 scripts/15_pre_hatch_diagnostic.py
"""
import csv
import itertools
import math
from collections import defaultdict

import numpy as np
import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

OUT_DIR = OUT / "walls_hybrid"
MARGIN_PT = 5.0
MIN_OBJECTS = 3
CELL_PT = 50.0
DBSCAN_EPS = 0.5
DBSCAN_MIN = 3
PALETTE = [(230, 30, 30), (0, 150, 0), (0, 80, 255), (240, 160, 0),
           (160, 0, 200), (0, 180, 180), (200, 0, 140), (120, 120, 0)]


def wall_bbox(w, k):
    half = w["mm"] / k / 2
    if w["orient"] == "v":
        return (w["c"] - half, w["a"], w["c"] + half, w["b"])
    return (w["a"], w["c"] - half, w["b"], w["c"] + half)


def extract_objects(page):
    """Плоские штрих-объекты: центр, угол mod180, lw. Только fill=False."""
    objs = []
    for l in page.lines:
        dx, dy = l["x1"] - l["x0"], l["bottom"] - l["top"]
        ang = math.degrees(math.atan2(dy, dx)) % 180.0
        objs.append({"cx": (l["x0"] + l["x1"]) / 2, "cy": (l["top"] + l["bottom"]) / 2,
                     "angle": ang, "lw": l.get("linewidth") or 0.1})
    for c in page.curves:
        if c.get("fill"):
            continue
        pts = c.get("pts") or []
        if len(pts) < 2:
            continue
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0)) % 180.0
        objs.append({"cx": (c["x0"] + c["x1"]) / 2, "cy": (c["top"] + c["bottom"]) / 2,
                     "angle": ang, "lw": c.get("linewidth") or 0.1})
    return objs


def center_grid(objs):
    grid = defaultdict(list)
    for i, o in enumerate(objs):
        grid[(int(o["cx"] // CELL_PT), int(o["cy"] // CELL_PT))].append(i)
    return grid


def objects_in_bbox(grid, objs, wb):
    x0, y0, x1, y1 = wb[0] - MARGIN_PT, wb[1] - MARGIN_PT, wb[2] + MARGIN_PT, wb[3] + MARGIN_PT
    out = []
    for ix in range(int(x0 // CELL_PT), int(x1 // CELL_PT) + 1):
        for iy in range(int(y0 // CELL_PT), int(y1 // CELL_PT) + 1):
            for i in grid.get((ix, iy), ()):
                o = objs[i]
                if x0 <= o["cx"] <= x1 and y0 <= o["cy"] <= y1:
                    out.append(o)
    return out


def circ_mean_std_deg(angles):
    """Среднее/СКО угла mod180 через удвоение угла."""
    z = np.exp(2j * np.radians(np.asarray(angles)))
    mean = (np.degrees(np.angle(z.mean())) / 2) % 180.0
    r = abs(z.mean())
    std = float(np.degrees(np.sqrt(max(-2.0 * np.log(max(r, 1e-12)), 0.0)) / 2.0)) if r > 0 else 90.0
    return float(mean), min(std, 90.0)


def hatch_features(w, objs, k):
    n = len(objs)
    if n < MIN_OBJECTS:
        return None
    wb = wall_bbox(w, k)
    area_mm2 = max((wb[2] - wb[0]) * (wb[3] - wb[1]) * k * k, 1e-9)
    angles = [o["angle"] for o in objs]
    ame, astd = circ_mean_std_deg(angles)
    # spacing: параллельная группа ±15° от mean, проекция центров на нормаль
    theta = math.radians(ame)
    nx, ny = -math.sin(theta), math.cos(theta)
    par = [o for o in objs if min(abs(o["angle"] - ame) % 180, 180 - abs(o["angle"] - ame) % 180) <= 15]
    gaps = []
    if len(par) >= 2:
        proj = sorted(o["cx"] * nx + o["cy"] * ny for o in par)
        gaps = [b - a for a, b in itertools.pairwise(proj) if b > a]
    spacing_mm = float(np.mean(gaps) * k) if gaps else float("nan")
    return {"n_lines": n, "angle_mean": ame, "angle_std": astd,
            "spacing_mean": spacing_mm, "density": n / area_mm2,
            "lw_mean": float(np.mean([o["lw"] for o in objs]))}


def pattern_name(feat):
    if feat is None:
        return "none"
    if feat["angle_std"] > 25:
        return "mixed"
    a = feat["angle_mean"]
    if a < 15 or a > 165:
        return "horizontal"
    if 75 <= a <= 105:
        return "vertical"
    return "diagonal"


def dbscan(X, eps=DBSCAN_EPS, min_samples=DBSCAN_MIN):
    """DBSCAN на numpy (sklearn отсутствует): pairwise distances, BFS."""
    n = len(X)
    if n == 0:
        return []
    d = np.sqrt(((X[:, None, :] - X[None, :, :]) ** 2).sum(axis=2))
    neigh = [list(np.where(d[i] <= eps)[0]) for i in range(n)]
    labels = np.full(n, -1, dtype=int)
    cid = 0
    for i in range(n):
        if labels[i] != -1 or len(neigh[i]) < min_samples:
            continue
        labels[i] = cid
        stack = list(neigh[i])
        while stack:
            j = stack.pop()
            if labels[j] == -2:
                labels[j] = cid
            if labels[j] != -1:
                continue
            labels[j] = cid
            if len(neigh[j]) >= min_samples:
                stack.extend(neigh[j])
        cid += 1
    return labels.tolist()


def find_legend(words):
    anchors = [w for w in words if "условн" in w["text"].lower()]
    if not anchors:
        return None, []
    a = anchors[0]
    near = [w for w in words
            if a["x0"] - 250 <= w["x0"] <= a["x1"] + 250 and a["top"] - 100 <= w["top"] <= a["top"] + 350]
    if not near:
        return (a["x0"], a["top"], a["x1"], a["bottom"]), [a]
    bbox = (max(min(w["x0"] for w in near) - 20, 0.0), max(min(w["top"] for w in near) - 20, 0.0),
            max(w["x1"] for w in near) + 20, max(w["bottom"] for w in near) + 20)
    return bbox, near


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    c = cfg()
    k = mm_per_pt(c)
    page = pdfplumber.open(pdf_path(c)).pages[0]
    page_w, page_h = page.width, page.height
    lines_n, curves_n, rects_n = len(page.lines), len(page.curves), len(page.rects)
    objs = extract_objects(page)
    grid = center_grid(objs)
    words = page.extract_words()
    print(f"lines={lines_n}, curves={curves_n}, rects={rects_n}, hatch_objs={len(objs)}")

    walls = jload("walls_v1.0.json")
    feats = []
    for w in walls:
        wb = wall_bbox(w, k)
        inside = objects_in_bbox(grid, objs, wb)
        f = hatch_features(w, inside, k)
        feats.append(f)

    # Кластеризация на стенах с паттерном (spacing NaN → медиана)
    idxs = [i for i, f in enumerate(feats) if f is not None]
    spacings = [feats[i]["spacing_mean"] for i in idxs if not math.isnan(feats[i]["spacing_mean"])]
    med_spacing = float(np.median(spacings)) if spacings else 0.0
    X = []
    for i in idxs:
        f = feats[i]
        sp = med_spacing if math.isnan(f["spacing_mean"]) else f["spacing_mean"]
        X.append([f["angle_mean"] / 180.0, f["angle_std"] / 90.0,
                  math.log1p(sp), math.log1p(f["density"] * 1e6), f["lw_mean"]])
    X = np.array(X, dtype=float)
    if len(X):
        mu, sd = X.mean(axis=0), X.std(axis=0)
        sd[sd == 0] = 1.0
        labels_arr = dbscan((X - mu) / sd)
    else:
        labels_arr = []
    label_of = {idxs[i]: int(labels_arr[i]) for i in range(len(idxs))}
    clusters = sorted({v for v in label_of.values() if v >= 0})
    n_noise = sum(1 for v in label_of.values() if v == -1)
    n_none = len(walls) - len(idxs)
    print(f"walls={len(walls)} with_pattern={len(idxs)} none={n_none} noise(-1)={n_noise}")
    print(f"clusters={len(clusters)} ids={clusters}")

    rows = []
    for wi, w in enumerate(walls):
        f = feats[wi]
        lab = label_of.get(wi, -2)  # -2 = паттерн отсутствует
        rows.append({"id": w["id"], "mm": w["mm"], "orient": w["orient"], "c": w["c"],
                     "a": w["a"], "b": w["b"],
                     "n_lines": f["n_lines"] if f else 0,
                     "angle_mean": round(f["angle_mean"], 2) if f else "",
                     "angle_std": round(f["angle_std"], 2) if f else "",
                     "spacing_mean": round(f["spacing_mean"], 3) if f and not math.isnan(f["spacing_mean"]) else "",
                     "density": f["density"] if f else "",
                     "lw_mean": round(f["lw_mean"], 3) if f else "",
                     "cluster": lab, "pattern": pattern_name(f), "_wb": wall_bbox(w, k), "_w": w})

    summary = []
    for cid in clusters:
        sub = [r for r in rows if r["cluster"] == cid]
        sp_vals = [r["spacing_mean"] for r in sub if r["spacing_mean"] != ""]
        summary.append({"cluster": cid, "count": len(sub),
                        "avg_angle": round(float(np.mean([r["angle_mean"] for r in sub])), 2),
                        "avg_spacing": round(float(np.mean(sp_vals)), 3) if sp_vals else "",
                        "avg_density": float(np.mean([r["density"] for r in sub])),
                        "avg_lw": round(float(np.mean([r["lw_mean"] for r in sub])), 3),
                        "example_ids": ";".join(r["id"] for r in sub[:5])})
        print(f"cluster {cid}: count={len(sub)} examples={[r['id'] for r in sub[:5]]}")
    with open(OUT_DIR / "walls_1268_hatch_features.csv", "w", newline="", encoding="utf-8") as fh:
        fields = ["id", "mm", "orient", "c", "a", "b", "n_lines", "angle_mean", "angle_std",
                  "spacing_mean", "density", "lw_mean", "cluster", "pattern"]
        wtr = csv.DictWriter(fh, fieldnames=fields)
        wtr.writeheader()
        for r in rows:
            wtr.writerow({kk: r[kk] for kk in fields})
    with open(OUT_DIR / "clusters_summary.csv", "w", newline="", encoding="utf-8") as fh:
        fields = ["cluster", "count", "avg_angle", "avg_spacing", "avg_density", "avg_lw", "example_ids"]
        wtr = csv.DictWriter(fh, fieldnames=fields)
        wtr.writeheader()
        wtr.writerows(summary)

    # Легенда
    bbox, near_words = find_legend(words)
    if bbox:
        lines_txt = []
        by_line = defaultdict(list)
        for w in near_words:
            by_line[round(w["top"])].append(w)
        for top in sorted(by_line):
            lines_txt.append(" ".join(w["text"] for w in sorted(by_line[top], key=lambda x: x["x0"])))
        (OUT_DIR / "legend.txt").write_text(
            f"legend_bbox_pt={tuple(round(v, 1) for v in bbox)}\n" + "\n".join(lines_txt) + "\n",
            encoding="utf-8")
        print(f"legend found bbox={tuple(round(v,1) for v in bbox)} words={len(near_words)}")
    else:
        (OUT_DIR / "legend.txt").write_text("legend not found\n", encoding="utf-8")
        print("legend not found")

    # Визуализация 42–48
    img_page = Image.open(OUT / "page.png").convert("RGB")
    bg = Image.blend(Image.new("RGB", img_page.size, (255, 255, 255)), img_page, 0.3)
    sx, sy = img_page.width / page_w, img_page.height / page_h
    f_big, f_font = None, None
    try:
        f_big = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 52)
        f_font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 26)
    except OSError:
        f_big = f_font = ImageFont.load_default()

    def draw_walls(base, items, color_fn, width=2):
        ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        for r in items:
            x0, y0, x1, y1 = r["_wb"]
            dr.rectangle([x0 * sx, y0 * sy, x1 * sx, y1 * sy], fill=color_fn(r), width=width)
        return Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")

    def titled(img, text):
        ImageDraw.Draw(img).text((20, 20), text, fill=(255, 0, 0), font=f_big)
        return img

    def cluster_color(r):
        if r["cluster"] < 0:
            return (160, 160, 160, 120)
        return PALETTE[r["cluster"] % len(PALETTE)] + (200,)

    img = draw_walls(bg, rows, cluster_color)
    titled(img, f"42 hatch clusters (n_clusters={len(clusters)}, noise={n_noise}, none={n_none})"
           ).save(OUT_DIR / "42_hatch_all.png")
    full = img_page
    for ci, cid in enumerate(clusters[:5]):
        sub = [r for r in rows if r["cluster"] == cid]
        img = draw_walls(bg, sub, lambda r, cid=cid: PALETTE[cid % len(PALETTE)] + (210,))
        img = titled(img, f"{43+ci} cluster {cid} (n={len(sub)})")
        tiles = []
        for r in sub[:3]:
            x0, y0, x1, y1 = r["_wb"]
            cx0, cy0 = max(x0 - 50, 0), max(y0 - 50, 0)
            cx1, cy1 = min(x1 + 50, page_w), min(y1 + 50, page_h)
            crop = full.crop((round(cx0 * sx), round(cy0 * sy), round(cx1 * sx), round(cy1 * sy)))
            d2 = ImageDraw.Draw(crop)
            d2.rectangle([((x0-cx0)*sx, (y0-cy0)*sy), ((x1-cx0)*sx, (y1-cy0)*sy)],
                         outline=(255, 0, 0), width=4)
            tile = Image.new("RGB", (crop.width, crop.height + 40), (255, 255, 255))
            tile.paste(crop, (0, 40))
            ImageDraw.Draw(tile).text((8, 6), f"{r['id']} mm={r['mm']} "
                                      f"ang={r['angle_mean']} sp={r['spacing_mean']} n={r['n_lines']}",
                                      fill=(255, 0, 0), font=f_font)
            tiles.append(tile)
        if tiles:
            W = max(t.width for t in tiles)
            strip = Image.new("RGB", (max(img.width, W), img.height + sum(t.height for t in tiles)), (255, 255, 255))
            strip.paste(img, (0, 0))
            yy = img.height
            for t in tiles:
                strip.paste(t, (0, yy))
                yy += t.height
            img = strip
        img.save(OUT_DIR / f"{43+ci}_hatch_cluster_{cid}.png")
    if bbox:
        x0, y0, x1, y1 = bbox
        crop = full.crop((round(max(x0,0)*sx), round(max(y0,0)*sy), round(x1*sx), round(y1*sy)))
        tile = Image.new("RGB", (crop.width, crop.height + 44), (255, 255, 255))
        tile.paste(crop, (0, 44))
        ImageDraw.Draw(tile).text((8, 6), "48 legend: Условные обозначения / материалы",
                                  fill=(255, 0, 0), font=f_font)
    else:
        tile = Image.new("RGB", (800, 200), (255, 255, 255))
        ImageDraw.Draw(tile).text((20, 80), "48 legend not found", fill=(255, 0, 0), font=f_big)
    tile.save(OUT_DIR / "48_hatch_legend.png")
    print(f"saved {OUT_DIR}/42-48 PNG + walls_1268_hatch_features.csv ({len(rows)}) + clusters_summary.csv + legend.txt")


if __name__ == "__main__":
    main()
