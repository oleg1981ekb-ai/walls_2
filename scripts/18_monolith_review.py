"""TASK 18: 234 стены (c4 монолит 229 + 5 pool из c3) — статический HTML review.

Фильтрует cluster_k5==4 (matched_type=monolith) из hatch_features_v2.csv,
добавляет 5 id из input/reviews/pool_for_task18.json (TASK 17 не-фасад),
вырезает каждый в out/monolith_crops/crop_{id}.png (окно 150x150pt),
добавляет серые прямоугольники соседних стен и пишет статический HTML.
Production (walls_v1.0, rooms_final, MANIFEST) не изменяется — только чтение.
Запуск: python3 scripts/18_monolith_review.py
"""
import collections
import csv
import json
import sys
from pathlib import Path

import pdfplumber
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from walls_2 import review
from walls_2.common import OUT, cfg, mm_per_pt, pdf_path

CSV_PATH = Path("out/walls_hybrid/walls_1268_hatch_features_v2.csv")
POOL_PATH = Path("input/reviews/pool_for_task18.json")
HTML_PATH = OUT / "monolith_review.html"
CROPS_DIR = OUT / "monolith_crops"
WALLS_CSV = OUT / "walls_hybrid" / "monolith_234_walls.csv"
SUMMARY_CSV = OUT / "walls_hybrid" / "monolith_234_summary.csv"


def load_c4(rows):
    c4 = [r for r in rows if r.get("cluster_k5") == "4"]
    assert len(c4) == 229, f"Expected 229 c4 walls, got {len(c4)}"
    assert all(r.get("type") == "monolith" for r in c4), "c4 walls must be type=monolith"
    return c4


def load_pool(rows_by_id, walls_by_id):
    pool = json.loads(POOL_PATH.read_text(encoding="utf-8"))
    ids = pool.get("not_fasad_ids") or []
    assert len(ids) == 5, f"Expected 5 pool ids, got {len(ids)}"
    walls = []
    for wid in ids:
        assert wid in rows_by_id, f"pool id {wid} not in hatch CSV"
        assert wid in walls_by_id, f"pool id {wid} not in walls_v1.0.json"
        assert walls_by_id[wid].get("type") is None, f"pool id {wid} type != null in walls_v1.0"
        walls.append(rows_by_id[wid])
    return walls


def wall_center(w):
    c, a, b = float(w["c"]), float(w["a"]), float(w["b"])
    return (c, (a + b) / 2) if w["orient"] == "v" else ((a + b) / 2, c)


def wall_bbox(w, k):
    half = float(w["mm"]) / k / 2
    c, a, b = float(w["c"]), float(w["a"]), float(w["b"])
    if w["orient"] == "v":
        return (c - half, a, c + half, b)
    return (a, c - half, b, c + half)


def add_grey_neighbors(crop_path, crop_box_pt, all_walls_bboxes, scale, skip_id):
    img = Image.open(crop_path).convert("RGBA")
    overlay = Image.new("RGBA", img.size, (255, 255, 255, 0))
    draw = ImageDraw.Draw(overlay)
    x0, y0, x1, y1 = crop_box_pt
    margin = 75
    for wall_id, (wx0, wy0, wx1, wy1) in all_walls_bboxes.items():
        if wall_id == skip_id:
            continue
        if wx1 < x0 - margin or wx0 > x1 + margin or wy1 < y0 - margin or wy0 > y1 + margin:
            continue
        draw.rectangle(
            [int((wx0 - x0) * scale), int((wy0 - y0) * scale),
             int((wx1 - x0) * scale), int((wy1 - y0) * scale)],
            outline=(128, 128, 128, 255), width=2)
    Image.alpha_composite(img, overlay).convert("RGB").save(crop_path)


def _esc(v):
    return (str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def build_static_page(items, out_path: Path):
    """Статический HTML: карточки пишет Python, JS — только showJSON."""
    n = len(items)
    lines = [
        "<!doctype html><html lang=\"ru\"><meta charset=\"utf-8\">",
        "<title>234 стены (монолит c4 + 5 pool) — HTML review</title>",
        "<style>body{font:15px system-ui;max-width:1100px;margin:24px auto;padding:0 12px}",
        ".card{border:1px solid #bbb;border-radius:8px;margin:12px 0;padding:10px;display:flex;gap:14px}",
        ".card img{max-width:420px;border:1px solid #ddd}",
        "label{display:block;margin:4px 0} button{padding:6px 12px}",
        "textarea{width:100%;height:220px;font:12px monospace}</style>",
        f'<div class="bar"><b>234 стены (монолит c4 229 + 5 pool)</b> — карточек: {n}</div>',
        '<button onclick="showJSON()">Показать JSON</button>',
        '<textarea id="json" readonly></textarea>',
    ]
    for it in items:
        esc_id, esc_title = _esc(it["id"]), _esc(it["title"])
        esc_text, esc_img = _esc(it["text"]), _esc(it["img"])
        lines.append(f'<div class="card" id="card_{esc_id}">')
        lines.append(f'  <img loading="lazy" src="{esc_img}" alt="{esc_id}">')
        lines.append(f'  <div><b>{esc_id}</b> · {esc_title}<p>{esc_text}</p>')
        lines.append(f'    <label><input type="radio" name="{esc_id}" value="монолит"> монолит</label>')
        lines.append(f'    <label><input type="radio" name="{esc_id}" value="не монолит"> не монолит</label>')
        lines.append("  </div></div>")
    lines.extend([
        "<script>",
        "function showJSON(){",
        "  var out = {};",
        "  document.querySelectorAll('.card').forEach(function(c){",
        "    var id = c.id.replace(/^card_/, '');",
        "    var r = c.querySelector('input[type=radio]:checked');",
        "    if (r) out[id] = r.value;",
        "  });",
        "  document.getElementById('json').value = JSON.stringify(out, null, 1);",
        "}",
        "</script></html>",
    ])
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def feat(w, key):
    return float(w.get(key, 0) or 0)


def build_items(walls234, page_png, all_walls_bboxes, scale):
    """walls234: [(row, source)] — crops в monolith_crops/, items [{id,title,text,img}]."""
    k = mm_per_pt(cfg())
    CROPS_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for wall, source in walls234:
        w_id = wall["id"]
        x, y = wall_center(wall)
        half = 75
        bbox = wall_bbox(wall, k)
        outline_pt = [(bbox[0], bbox[1]), (bbox[2], bbox[1]), (bbox[2], bbox[3]), (bbox[0], bbox[3])]
        review.crop(str(page_png), scale, x, y, half,
                    out=f"monolith_crops/crop_{w_id}.png", outline=outline_pt)
        add_grey_neighbors(CROPS_DIR / f"crop_{w_id}.png",
                           (x - half, y - half, x + half, y + half),
                           all_walls_bboxes, scale, skip_id=w_id)
        items.append({
            "id": w_id,
            "title": f"{w_id} · {wall['mm']} мм · {wall['orient']} · {source}",
            "text": (f"angle={feat(wall, 'angle_mean'):.1f}°, std={feat(wall, 'angle_std'):.1f}°, "
                     f"density={feat(wall, 'density'):.2e}, lw={feat(wall, 'lw_mean'):.2f}"),
            "img": f"monolith_crops/crop_{w_id}.png",
        })
    return items


def save_csv_walls(walls234):
    fields = ["id", "source", "mm", "orient", "c", "a", "b",
              "angle_mean", "angle_std", "density", "lw_mean"]
    WALLS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(WALLS_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for wall, source in walls234:
            writer.writerow({
                "id": wall["id"], "source": source, "mm": wall["mm"],
                "orient": wall["orient"], "c": wall["c"], "a": wall["a"], "b": wall["b"],
                "angle_mean": feat(wall, "angle_mean"), "angle_std": feat(wall, "angle_std"),
                "density": feat(wall, "density"), "lw_mean": feat(wall, "lw_mean"),
            })
    return WALLS_CSV


def summary_rows(walls234):
    rows_only = [w for w, _ in walls234]
    mm_counts = collections.Counter(w["mm"] for w in rows_only)
    orient_counts = collections.Counter(w["orient"] for w in rows_only)
    rows = [("c4", sum(1 for _, s in walls234 if s == "c4")),
            ("pool", sum(1 for _, s in walls234 if s == "pool")),
            ("total", len(rows_only))]
    for mm_val in sorted(mm_counts, key=lambda v: float(v)):
        rows.append((f"by_mm_{mm_val}", mm_counts[mm_val]))
    rows.append(("by_orient_v", orient_counts.get("v", 0)))
    rows.append(("by_orient_h", orient_counts.get("h", 0)))
    for key, label, fmt in [("angle_mean", "avg_angle", ".1f"), ("angle_std", "avg_std", ".1f"),
                            ("density", "avg_density", ".2e"), ("lw_mean", "avg_lw", ".2f")]:
        vals = [feat(w, key) for w in rows_only]
        rows.append((label, format(sum(vals) / len(vals), fmt)))
    return rows


def save_csv_summary(walls234):
    with open(SUMMARY_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["metric", "value"])
        writer.writerows(summary_rows(walls234))
    return SUMMARY_CSV


def main():
    with open(CSV_PATH, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1268, f"hatch CSV rows != 1268 (got {len(rows)})"
    rows_by_id = {r["id"]: r for r in rows}
    walls_v1 = json.loads((OUT / "walls_v1.0.json").read_text(encoding="utf-8"))
    walls_by_id = {w["id"]: w for w in walls_v1}

    c4 = load_c4(rows)
    pool = load_pool(rows_by_id, walls_by_id)
    labelled = [(r, "c4") for r in c4] + [(r, "pool") for r in pool]
    ids = [w["id"] for w, _ in labelled]
    assert len(ids) == len(set(ids)) == 234, f"dedup failed: {len(ids)} total, {len(set(ids))} unique"
    assert not ({r["id"] for r in c4} & {r["id"] for r in pool}), "c4/pool overlap"
    labelled.sort(key=lambda t: t[0]["id"])

    with pdfplumber.open(pdf_path()) as pdf:
        page = pdf.pages[0]
    page_png = OUT / "page.png"
    assert page_png.exists(), "out/page.png not found"
    scale = Image.open(page_png).width / page.width

    k = mm_per_pt(cfg())
    all_bboxes = {w["id"]: wall_bbox(w, k) for w in walls_v1}
    items = build_items(labelled, page_png, all_bboxes, scale)
    build_static_page(items, HTML_PATH)
    save_csv_walls(labelled)
    save_csv_summary(labelled)

    srows = dict(summary_rows(labelled))
    print(json.dumps({
        "c4": srows["c4"], "pool": srows["pool"], "total": srows["total"],
        "unique": len(set(ids)),
        "pool_ids": sorted(r["id"] for r in pool),
        "by_mm": {kk[6:]: vv for kk, vv in srows.items() if kk.startswith("by_mm_")},
        "by_orient": {"v": srows["by_orient_v"], "h": srows["by_orient_h"]},
        "avg_angle": srows["avg_angle"], "avg_std": srows["avg_std"],
        "avg_density": srows["avg_density"], "avg_lw": srows["avg_lw"],
        "html": str(HTML_PATH), "cards": len(items),
        "crops": len(list(CROPS_DIR.glob("crop_*.png"))),
        "walls_csv": str(WALLS_CSV), "summary_csv": str(SUMMARY_CSV),
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
