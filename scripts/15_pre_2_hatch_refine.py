"""TASK 15-pre-2: refine диагностики штриховки (3 fix + legend matching).

Отличия от 15-pre (scripts/15_pre_hatch_diagnostic.py):
FIX 1: угол кривых по сегментам pts[i]->pts[i+1], взвешивание по длинам сегментов.
FIX 2: inset bbox: inset_normal=min(2.5pt, 0.35*толщина_pt) поперёк стены
       (буквальные 2.5pt с каждой стороны инвертируют стены 100мм=2.84pt),
       inset_length=2.5pt вдоль стены.
FIX 3: spacing считается только при angle_std<15° (однородный паттерн), иначе None.
FIX 4: сопоставление с легендой «Условные обозначения» (фасад/монолит/газобетон/кирпич):
       эталоны из swatch-боксов слева от подписей; fallback — прототипы из PNG 48.
Кластеризация: KMeans (своя реализация на numpy, sklearn нет): K=4 по стенам с паттерном
+ кластер 0 dominant (без штриховки, <3 сегментов) = 5 кластеров; elbow K=2..7 в логе.
Матчинг: евклидово расстояние центроид↔эталон в scaled [0,1] пространстве признаков;
confidence high/med при d<=0.35/0.55, иначе cluster→unknown.
Вход: input/sheet.pdf, out/walls_v1.0.json, out/page.png, out/walls_hybrid/legend.txt.
Выход: out/walls_hybrid/ — PNG 50–55, walls_1268_hatch_features_v2.csv, clusters_v2_summary.csv.
Запуск: python3 scripts/15_pre_2_hatch_refine.py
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
INSET_PT = 2.5
CELL_PT = 50.0
MIN_OBJECTS = 3
K_PATTERNED = 4
SEED = 42
MATCH_HIGH = 0.35
MATCH_MED = 0.55
PALETTE = [(230, 30, 30), (0, 150, 0), (0, 80, 255), (240, 160, 0),
           (160, 0, 200), (0, 180, 180), (200, 0, 140)]
TYPE_NAMES = ["fasad", "monolith", "gazobeton", "brick"]
# Fallback-эталоны (raw-признаки), если swatch-бокс легенды пуст (см. PNG 48 из 15-pre).
FALLBACK_PROTO = {
    "fasad": {"angle_mean": 90.0, "angle_std": 45.0, "spacing": None, "density": 0.0005, "lw_mean": 0.35},
    "monolith": {"angle_mean": 45.0, "angle_std": 8.0, "spacing": 10.0, "density": 0.0012, "lw_mean": 0.25},
    "gazobeton": {"angle_mean": 45.0, "angle_std": 40.0, "spacing": None, "density": 0.00005, "lw_mean": 0.5},
    "brick": {"angle_mean": 45.0, "angle_std": 10.0, "spacing": 35.0, "density": 0.00015, "lw_mean": 0.5},
}
LEGEND_KEYS = {"fasad": "фасадн", "monolith": "монолитн", "gazobeton": "газобетонные", "brick": "кирпичн"}


def get_font(size, bold=False):
    name = "Arial Bold.ttf" if bold else "Arial.ttf"
    try:
        return ImageFont.truetype(f"/System/Library/Fonts/Supplemental/{name}", size)
    except OSError:
        return ImageFont.load_default()


def wall_bbox_inset(w, k, inset_pt=INSET_PT):
    """FIX 2: bbox с inset; поперёк стены inset ограничен 0.35*толщины (иначе инверсия)."""
    thick_pt = w["mm"] / k
    half = thick_pt / 2
    inset_n = min(inset_pt, 0.35 * thick_pt)
    length_pt = w["b"] - w["a"]
    inset_l = min(inset_pt, 0.25 * length_pt)
    if w["orient"] == "v":
        return (w["c"] - half + inset_n, w["a"] + inset_l, w["c"] + half - inset_n, w["b"] - inset_l)
    return (w["a"] + inset_l, w["c"] - half + inset_n, w["b"] - inset_l, w["c"] + half - inset_n)


def curve_segments(curve):
    """FIX 1: сегменты pts[i]->pts[i+1] с углом и длиной."""
    pts = curve.get("pts") or []
    segs = []
    for (x0, y0), (x1, y1) in itertools.pairwise(pts):
        length = math.hypot(x1 - x0, y1 - y0)
        if length <= 0:
            continue
        segs.append({"cx": (x0 + x1) / 2, "cy": (y0 + y1) / 2,
                     "angle": math.degrees(math.atan2(y1 - y0, x1 - x0)) % 180.0,
                     "length": length, "lw": curve.get("linewidth") or 0.1})
    return segs


def extract_segments(page):
    """Все сегменты: lines по 1 сегменту + curve segments (fill=False)."""
    segs = []
    for l in page.lines:
        length = math.hypot(l["x1"] - l["x0"], l["bottom"] - l["top"])
        if length <= 0:
            continue
        segs.append({"cx": (l["x0"] + l["x1"]) / 2, "cy": (l["top"] + l["bottom"]) / 2,
                     "angle": math.degrees(math.atan2(l["bottom"] - l["top"], l["x1"] - l["x0"])) % 180.0,
                     "length": length, "lw": l.get("linewidth") or 0.1})
    n_curves = 0
    for c in page.curves:
        if c.get("fill"):
            continue
        cs = curve_segments(c)
        if cs:
            n_curves += 1
            segs.extend(cs)
    return segs, n_curves


def center_grid(segs):
    grid = defaultdict(list)
    for i, s in enumerate(segs):
        grid[(int(s["cx"] // CELL_PT), int(s["cy"] // CELL_PT))].append(i)
    return grid


def segs_in_bbox(grid, segs, wb):
    out = []
    for ix in range(int(wb[0] // CELL_PT), int(wb[2] // CELL_PT) + 1):
        for iy in range(int(wb[1] // CELL_PT), int(wb[3] // CELL_PT) + 1):
            for i in grid.get((ix, iy), ()):
                s = segs[i]
                if wb[0] <= s["cx"] <= wb[2] and wb[1] <= s["cy"] <= wb[3]:
                    out.append(s)
    return out


def weighted_angle_stats(items):
    """Циркулярно (mod180) среднее/СКО углов, вес = длина сегмента (FIX 1)."""
    w = np.array([s["length"] for s in items], dtype=float)
    z = np.sum(w * np.exp(2j * np.radians([s["angle"] for s in items]))) / w.sum()
    mean = (np.degrees(np.angle(z)) / 2) % 180.0
    r = abs(z)
    std = float(np.degrees(np.sqrt(max(-2.0 * math.log(max(r, 1e-12)), 0.0)) / 2.0)) if r > 0 else 90.0
    return float(mean), min(std, 90.0)


def spacing_mm(items, angle_mean, k):
    """FIX 3: spacing только для однородного паттерна (std<15° проверяется вызывающим)."""
    theta = math.radians(angle_mean)
    nx, ny = -math.sin(theta), math.cos(theta)
    par = [s for s in items
           if min(abs(s["angle"] - angle_mean) % 180, 180 - abs(s["angle"] - angle_mean) % 180) <= 15]
    if len(par) < 2:
        return None
    proj = sorted(s["cx"] * nx + s["cy"] * ny for s in par)
    gaps = [b - a for a, b in itertools.pairwise(proj) if b > a]
    return float(np.mean(gaps) * k) if gaps else None


def features_from_items(items, area_mm2, k):
    n = len(items)
    if n < MIN_OBJECTS:
        return None
    ame, astd = weighted_angle_stats(items)
    sp = spacing_mm(items, ame, k) if astd < 15.0 else None  # FIX 3
    return {"n_lines": n, "angle_mean": ame, "angle_std": astd, "spacing": sp,
            "density": n / max(area_mm2, 1e-9),
            "lw_mean": float(np.average([s["lw"] for s in items], weights=[s["length"] for s in items]))}


def raw_vector(f, median_spacing):
    sp = median_spacing if f["spacing"] is None else f["spacing"]
    return np.array([f["angle_mean"] / 180.0, f["angle_std"] / 90.0,
                     math.log1p(sp), math.log1p(f["density"] * 1e6), f["lw_mean"]], dtype=float)


class Scaler:
    """Робастный скейл признаков паттерн-стен в [0,1] по перцентилям 2–98."""
    def __init__(self, X):
        self.lo = np.percentile(X, 2, axis=0)
        self.hi = np.percentile(X, 98, axis=0)
        self.hi[self.hi == self.lo] = self.lo[self.hi == self.lo] + 1.0

    def __call__(self, X):
        return np.clip((np.asarray(X, dtype=float) - self.lo) / (self.hi - self.lo), 0.0, 1.0)


def kmeans(X, n_clusters, seed=SEED, iters=100):
    """KMeans на numpy: kmeans++ инициализация (seed), детерминирован."""
    rng = np.random.default_rng(seed)
    n = len(X)
    centers = [X[rng.integers(n)]]
    for _ in range(n_clusters - 1):
        d2 = np.min(((X[:, None, :] - np.array(centers)[None]) ** 2).sum(axis=2), axis=1)
        probs = d2 / d2.sum() if d2.sum() > 0 else np.full(n, 1.0 / n)
        centers.append(X[rng.choice(n, p=probs)])
    centers = np.array(centers, dtype=float)
    labels = np.zeros(n, dtype=int)
    for _ in range(iters):
        dist = ((X[:, None, :] - centers[None]) ** 2).sum(axis=2)
        new_labels = np.argmin(dist, axis=1)
        new_centers = centers.copy()
        for j in range(n_clusters):
            members = X[new_labels == j]
            if len(members):
                new_centers[j] = members.mean(axis=0)
        if np.array_equal(new_labels, labels) and np.allclose(new_centers, centers):
            labels = new_labels
            break
        labels, centers = new_labels, new_centers
    inertia = float(((X - centers[labels]) ** 2).sum())
    return labels, centers, inertia


def legend_prototypes(words, segs, grid, k):
    """FIX 4: эталоны из swatch-боксов слева от подписей; fallback — FALLBACK_PROTO."""
    protos, sources = {}, {}
    for tname, key in LEGEND_KEYS.items():
        cands = [w for w in words if key in w["text"].lower() and w["top"] > 700]
        feat = None
        if cands:
            w = min(cands, key=lambda x: x["top"])
            cy = (w["top"] + w["bottom"]) / 2
            # swatch-полоса узкая (~5pt по высоте); широкий бокс захватывает
            # размерные риски/подписи толщины слева (проверено по PNG 53).
            box = (w["x0"] - 92, cy - 5, w["x0"] - 10, cy + 5)
            items = segs_in_bbox(grid, segs, box)
            area_mm2 = (box[2] - box[0]) * (box[3] - box[1]) * k * k
            feat = features_from_items(items, area_mm2, k)
        if feat is not None:
            protos[tname] = feat
            sources[tname] = f"legend box n={feat['n_lines']}"
        else:
            protos[tname] = FALLBACK_PROTO[tname]
            sources[tname] = "fallback prototype (PNG48)"
    return protos, sources


def find_legend_bbox(words):
    anchors = [w for w in words if "условн" in w["text"].lower()]
    if not anchors:
        return None
    a = anchors[0]
    near = [w for w in words
            if a["x0"] - 250 <= w["x0"] <= a["x1"] + 250 and a["top"] - 100 <= w["top"] <= a["top"] + 350]
    if not near:
        return (a["x0"], a["top"], a["x1"], a["bottom"])
    return (max(min(w["x0"] for w in near) - 20, 0.0), max(min(w["top"] for w in near) - 20, 0.0),
            max(w["x1"] for w in near) + 20, max(w["bottom"] for w in near) + 20)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    c = cfg()
    k = mm_per_pt(c)
    page = pdfplumber.open(pdf_path(c)).pages[0]
    page_w, page_h = page.width, page.height
    segs, n_curves = extract_segments(page)
    grid = center_grid(segs)
    words = page.extract_words()
    print(f"lines={len(page.lines)}, curves={len(page.curves)}, rects={len(page.rects)}")
    print(f"FIX1: {n_curves} fill=False curves -> {len(segs)} segments (incl. lines)")

    walls = jload("walls_v1.0.json")
    feats = []
    for w in walls:
        wb = wall_bbox_inset(w, k)
        items = segs_in_bbox(grid, segs, wb)  # FIX 2
        area_mm2 = (wb[2] - wb[0]) * (wb[3] - wb[1]) * k * k
        feats.append(features_from_items(items, area_mm2, k))

    idxs = [i for i, f in enumerate(feats) if f is not None]
    n_none = len(walls) - len(idxs)
    n_spacing_valid = sum(1 for f in feats if f is not None and f["spacing"] is not None)
    print(f"FIX2: walls with pattern={len(idxs)} (15-pre было 1234), none={n_none}")
    print(f"FIX3: valid spacing={n_spacing_valid} (std<15°), None={len(idxs) - n_spacing_valid}")

    sp_vals = [feats[i]["spacing"] for i in idxs if feats[i]["spacing"] is not None]
    median_spacing = float(np.median(sp_vals)) if sp_vals else 30.0
    X_raw = np.array([raw_vector(feats[i], median_spacing) for i in idxs])
    scaler = Scaler(X_raw)
    X = scaler(X_raw)

    for kk in range(2, 8):  # elbow (лог)
        _, _, inertia = kmeans(X, kk)
        print(f"elbow K={kk}: inertia={inertia:.2f}")

    labels_arr, centers, _ = kmeans(X, K_PATTERNED)
    proto, proto_src = legend_prototypes(words, segs, grid, k)  # FIX 4
    for tname in TYPE_NAMES:
        pf = proto[tname]
        print(f"legend {tname} [{proto_src[tname]}]: angle={pf['angle_mean']:.1f} std={pf['angle_std']:.1f} "
              f"spacing={pf['spacing']} density={pf['density']:.2e} lw={pf['lw_mean']:.2f}")
    proto_X = scaler(np.array([raw_vector(proto[t], median_spacing) for t in TYPE_NAMES]))

    # Жадное уникальное сопоставление кластер->тип по возрастанию расстояния
    pairs = sorted((float(np.linalg.norm(centers[ci] - proto_X[ti])), ci, ti)
                   for ci in range(K_PATTERNED) for ti in range(len(TYPE_NAMES)))
    cluster_type, cluster_dist, used_t, used_c = {}, {}, set(), set()
    for dist, ci, ti in pairs:
        if ci in used_c or ti in used_t:
            continue
        used_c.add(ci)
        used_t.add(ti)
        cluster_type[ci], cluster_dist[ci] = TYPE_NAMES[ti], dist

    def confidence_of(dist):
        if dist <= MATCH_HIGH:
            return "high"
        if dist <= MATCH_MED:
            return "med"
        return "low"

    label_of, type_of, conf_of = {}, {}, {}
    for pos, wi in enumerate(idxs):
        ci = int(labels_arr[pos])  # 0..3 patterned -> cluster_k5 1..4
        dist = cluster_dist[ci]
        conf = confidence_of(dist)
        label_of[wi] = ci + 1
        type_of[wi] = cluster_type[ci] if conf != "low" else "unknown"
        conf_of[wi] = conf
    for wi in range(len(walls)):
        if wi not in label_of:
            label_of[wi], type_of[wi], conf_of[wi] = 0, "none", "high"

    counts = defaultdict(int)
    for wi in range(len(walls)):
        counts[label_of[wi]] += 1
    n_types_present = len({type_of[i] for i in idxs if type_of[i] != "unknown"})
    n_unknown = sum(1 for i in idxs if type_of[i] == "unknown")
    print(f"clusters total={len(counts)} sizes={dict(sorted(counts.items()))}")
    for ci in range(K_PATTERNED):
        print(f"cluster {ci+1}: type={cluster_type[ci]} dist={cluster_dist[ci]:.3f} "
              f"conf={confidence_of(cluster_dist[ci])}")
    print(f"matched types={n_types_present}/4 unknown walls={n_unknown}")

    rows, summary = [], []
    for wi, w in enumerate(walls):
        f = feats[wi]
        rows.append({"id": w["id"], "mm": w["mm"], "orient": w["orient"], "c": w["c"], "a": w["a"], "b": w["b"],
                     "n_lines": f["n_lines"] if f else 0,
                     "angle_mean": round(f["angle_mean"], 2) if f else "",
                     "angle_std": round(f["angle_std"], 2) if f else "",
                     "spacing": round(f["spacing"], 3) if f and f["spacing"] is not None else "",
                     "density": f["density"] if f else "",
                     "lw_mean": round(f["lw_mean"], 3) if f else "",
                     "cluster_k5": label_of[wi], "type": type_of[wi], "confidence": conf_of[wi],
                     "_wb": wall_bbox_inset(w, k)})
    for cid in sorted(counts):
        sub = [r for r in rows if r["cluster_k5"] == cid]
        spv = [r["spacing"] for r in sub if r["spacing"] != ""]
        if cid == 0:
            mtype, mconf = "none", "high"
        else:
            mtype = sub[0]["type"]
            mconf = sub[0]["confidence"]
        summary.append({"cluster": cid, "count": len(sub),
                        "avg_angle": round(float(np.mean([r["angle_mean"] for r in sub if r["angle_mean"] != ""])), 2) if any(r["angle_mean"] != "" for r in sub) else "",
                        "avg_std": round(float(np.mean([r["angle_std"] for r in sub if r["angle_std"] != ""])), 2) if any(r["angle_std"] != "" for r in sub) else "",
                        "avg_spacing": round(float(np.mean(spv)), 3) if spv else "",
                        "avg_density": float(np.mean([r["density"] for r in sub if r["density"] != ""])) if any(r["density"] != "" for r in sub) else "",
                        "avg_lw": round(float(np.mean([r["lw_mean"] for r in sub if r["lw_mean"] != ""])), 3) if any(r["lw_mean"] != "" for r in sub) else "",
                        "matched_type": mtype, "confidence": mconf,
                        "example_ids": ";".join(r["id"] for r in sub[:5])})
    with open(OUT_DIR / "walls_1268_hatch_features_v2.csv", "w", newline="", encoding="utf-8") as fh:
        fields = ["id", "mm", "orient", "c", "a", "b", "n_lines", "angle_mean", "angle_std",
                  "spacing", "density", "lw_mean", "cluster_k5", "type", "confidence"]
        wtr = csv.DictWriter(fh, fieldnames=fields)
        wtr.writeheader()
        for r in rows:
            wtr.writerow({kk: r[kk] for kk in fields})
    with open(OUT_DIR / "clusters_v2_summary.csv", "w", newline="", encoding="utf-8") as fh:
        fields = ["cluster", "count", "avg_angle", "avg_std", "avg_spacing", "avg_density",
                  "avg_lw", "matched_type", "confidence", "example_ids"]
        wtr = csv.DictWriter(fh, fieldnames=fields)
        wtr.writeheader()
        wtr.writerows(summary)

    # Визуализация 50–55
    img_page = Image.open(OUT / "page.png").convert("RGB")
    bg = Image.blend(Image.new("RGB", img_page.size, (255, 255, 255)), img_page, 0.3)
    sx, sy = img_page.width / page_w, img_page.height / page_h
    f_big, f_font = get_font(52, bold=True), get_font(26)

    def draw(items, color_fn):
        ov = Image.new("RGBA", bg.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        for r in items:
            x0, y0, x1, y1 = r["_wb"]
            dr.rectangle([x0 * sx, y0 * sy, x1 * sx, y1 * sy], fill=color_fn(r), width=2)
        return Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB")

    def titled(img, text):
        ImageDraw.Draw(img).text((20, 20), text, fill=(255, 0, 0), font=f_big)
        return img

    def cluster_color(r):
        return PALETTE[r["cluster_k5"] % len(PALETTE)] + (200,) if r["cluster_k5"] > 0 else (160, 160, 160, 120)

    img = titled(draw(rows, cluster_color),
                 f"50 KMeans clusters n={len(counts)} (0=dominant none={counts.get(0,0)})")
    img.save(OUT_DIR / "50_all_clusters.png")
    titled(draw([r for r in rows if r["cluster_k5"] == 0], lambda r: (160, 160, 160, 200)),
           f"51 dominant none (n={counts.get(0,0)})").save(OUT_DIR / "51_dominant.png")

    full = img_page
    for cid in sorted(c for c in counts if c > 0):
        sub = [r for r in rows if r["cluster_k5"] == cid]
        img = titled(draw(sub, lambda r, cid=cid: PALETTE[cid % len(PALETTE)] + (210,)),
                     f"52 cluster {cid} type={sub[0]['type']} conf={sub[0]['confidence']} n={len(sub)}")
        tiles = []
        for r in sub[:3]:
            x0, y0, x1, y1 = r["_wb"]
            cx0, cy0 = max(x0 - 50, 0), max(y0 - 50, 0)
            cx1, cy1 = min(x1 + 50, page_w), min(y1 + 50, page_h)
            crop = full.crop((round(cx0 * sx), round(cy0 * sy), round(cx1 * sx), round(cy1 * sy)))
            ImageDraw.Draw(crop).rectangle([((x0-cx0)*sx, (y0-cy0)*sy), ((x1-cx0)*sx, (y1-cy0)*sy)],
                                           outline=(255, 0, 0), width=4)
            tile = Image.new("RGB", (crop.width, crop.height + 40), (255, 255, 255))
            tile.paste(crop, (0, 40))
            ImageDraw.Draw(tile).text((8, 6), f"{r['id']} type={r['type']} ang={r['angle_mean']} "
                                      f"std={r['angle_std']} sp={r['spacing']} n={r['n_lines']}",
                                      fill=(255, 0, 0), font=f_font)
            tiles.append(tile)
        if tiles:
            strip = Image.new("RGB", (max(img.width, max(t.width for t in tiles)),
                                      img.height + sum(t.height for t in tiles)), (255, 255, 255))
            strip.paste(img, (0, 0))
            yy = img.height
            for t in tiles:
                strip.paste(t, (0, yy))
                yy += t.height
            img = strip
        img.save(OUT_DIR / f"52_cluster_{cid}.png")

    bbox = find_legend_bbox(words)
    if bbox:
        x0, y0, x1, y1 = bbox
        crop = full.crop((round(max(x0, 0) * sx), round(max(y0, 0) * sy), round(x1 * sx), round(y1 * sy)))
        panel_lines = ["53 legend match:"] + [
            f"cluster {s['cluster']}: {s['matched_type']} ({s['confidence']}) n={s['count']}" for s in summary]
        panel_w = 620
        tile = Image.new("RGB", (crop.width + panel_w, max(crop.height, 44) + 40), (255, 255, 255))
        tile.paste(crop, (0, 40))
        dr = ImageDraw.Draw(tile)
        dr.text((8, 6), "53 legend: Условные обозначения / типы", fill=(255, 0, 0), font=f_font)
        yy = 50
        for ln in panel_lines:
            dr.text((crop.width + 16, yy), ln, fill=(0, 0, 0), font=f_font)
            yy += 34
    else:
        tile = Image.new("RGB", (900, 300), (255, 255, 255))
        ImageDraw.Draw(tile).text((20, 80), "53 legend not found", fill=(255, 0, 0), font=f_big)
    tile.save(OUT_DIR / "53_legend_match.png")

    unk = [r for r in rows if r["type"] == "unknown"]
    titled(draw(unk, lambda r: (230, 30, 30, 210)),
           f"54 unknown (n={len(unk)})").save(OUT_DIR / "54_unknown.png")

    def conf_color(r):
        if r["type"] == "none":
            return (160, 160, 160, 120)
        return {"high": (0, 160, 0, 200), "med": (240, 160, 0, 200), "low": (230, 30, 30, 200)}[r["confidence"]]

    titled(draw(rows, conf_color),
           f"55 confidence high/med/low (n_none={counts.get(0,0)} grey)").save(OUT_DIR / "55_confidence.png")
    print(f"saved PNG 50-55 + walls_1268_hatch_features_v2.csv ({len(rows)}) + clusters_v2_summary.csv")


if __name__ == "__main__":
    main()
