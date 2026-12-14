"""TASK 16: 77 стен c3 (фасад) — статический HTML review (карточки пишет Python).
Фильтрует 77 стен cluster_k5==3/type=fasad, вырезает каждый в crop_*.png,
добавляет серые прямоугольники соседних стен и пишет статический HTML со
карточками (без JS-рендера). В браузере только showJSON — выводит решение.
"""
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
HTML_PATH = OUT / "fasad_review.html"
SUMMARY_PATH = OUT / "fasad_77_summary.csv"


def load_fasad_77(csv_path: Path):
    """Фильтрует cluster_k5==3 И type=='fasad'; assert len==77."""
    with open(csv_path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    fasad = [r for r in rows if r.get("cluster_k5") == "3" and r.get("type") == "fasad"]
    assert len(fasad) == 77, f"Expected 77 fasad walls, got {len(fasad)}"
    return fasad


def wall_center(w):
    """v → (c, (a+b)/2); h → ((a+b)/2, c)"""
    orient = w["orient"]
    c, a, b = float(w["c"]), float(w["a"]), float(w["b"])
    if orient == "v":
        return (c, (a + b) / 2)
    else:
        return ((a + b) / 2, c)


def wall_bbox(w, k):
    """half_thick_pt = mm/k/2, k=mm_per_pt(cfg());
       v: (c-half, a, c+half, b); h: (a, c-half, b, c+half)"""
    half = float(w["mm"]) / k / 2
    c, a, b = float(w["c"]), float(w["a"]), float(w["b"])
    orient = w["orient"]
    if orient == "v":
        return (c - half, a, c + half, b)
    else:
        return (a, c - half, b, c + half)


def add_grey_neighbors(crop_path, crop_box_pt, all_walls_bboxes, scale, skip_id):
    """Draw grey rectangles for OTHER walls whose bbox intersects crop_box (x±75, y±75).
    crop_box_pt: (x0, y0, x1, y1) in pt (the crop box). Transformed: px = (wx - x0)*scale.
    Outline grey width 2. Saves back to crop_path."""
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
        px0 = int((wx0 - x0) * scale)
        py0 = int((wy0 - y0) * scale)
        px1 = int((wx1 - x0) * scale)
        py1 = int((wy1 - y0) * scale)
        draw.rectangle([px0, py0, px1, py1], outline=(128, 128, 128, 255), width=2)
    result = Image.alpha_composite(img, overlay).convert("RGB")
    result.save(crop_path)


def build_static_page(items, out_path: Path):
    """Пишет статический HTML: список строк карточек .card (img/title/text/2 radio),
    кнопка showJSON, textarea json, один маленький <script> только для showJSON."""
    lines = [
        "<!doctype html><html lang=\"ru\"><meta charset=\"utf-8\">",
        "<title>77 стен c3 (фасад) — подтверди до исключения</title>",
        "<style>body{font:15px system-ui;max-width:1100px;margin:24px auto;padding:0 12px}",
        ".card{border:1px solid #bbb;border-radius:8px;margin:12px 0;padding:10px;display:flex;gap:14px}",
        ".card img{max-width:420px;border:1px solid #ddd}",
        "label{display:block;margin:4px 0} button{padding:6px 12px}",
        "textarea{width:100%;height:220px;font:12px monospace}</style>",
        f'<div class="bar"><b>77 стен c3 (фасад)</b> — решено <span>0</span> из {len(items)}</div>',
        '<button onclick="showJSON()">Показать решение</button>',
        '<textarea id="json" readonly></textarea>',
    ]
    for it in items:
        esc_id = _esc(it["id"])
        esc_title = _esc(it["title"])
        esc_text = _esc(it["text"])
        esc_img = _esc(it["img"])
        lines.append(f'<div class="card" id="card_{esc_id}">')
        lines.append(f'  <img src="{esc_img}" alt="{esc_id}">')
        lines.append(f'  <div><b>{esc_id}</b> · {esc_title}<p>{esc_text}</p>')
        lines.append(f'    <label><input type="radio" name="{esc_id}" value="фасад"> фасад</label>')
        lines.append(f'    <label><input type="radio" name="{esc_id}" value="не фасад"> не фасад</label>')
        lines.append("  </div>")
        lines.append("</div>")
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


def _esc(v):
    return (str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def build_items(walls77, page_png, all_walls_bboxes, scale):
    """Режет crops + grey-соседей, собирает items [{id,title,text,img}]."""
    k = mm_per_pt(cfg())
    items = []
    for wall in walls77:
        w_id = wall["id"]
        orient = wall["orient"]
        center_pt = wall_center(wall)
        x, y = center_pt
        half = 75
        bbox = wall_bbox(wall, k)
        outline_pt = [(bbox[0], bbox[1]), (bbox[2], bbox[1]), (bbox[2], bbox[3]), (bbox[0], bbox[3])]
        review.crop(str(page_png), scale, x, y, half, out=f"crop_{w_id}.png", outline=outline_pt)
        crop_box_pt = (x - half, y - half, x + half, y + half)
        add_grey_neighbors(OUT / f"crop_{w_id}.png", crop_box_pt, all_walls_bboxes, scale, skip_id=w_id)
        angle_mean = float(wall.get("angle_mean", 0) or 0)
        angle_std = float(wall.get("angle_std", 0) or 0)
        density = float(wall.get("density", 0) or 0)
        lw_mean = float(wall.get("lw_mean", 0) or 0)
        items.append({
            "id": w_id,
            "title": f"{w_id} · {wall['mm']} мм · {orient}",
            "text": f"angle={angle_mean:.1f}°, std={angle_std:.1f}°, density={density:.2e}, lw={lw_mean:.2f}",
            "img": f"crop_{w_id}.png",
        })
    return items


def save_csv_walls(walls77, scale):
    k = mm_per_pt(cfg())
    rows = []
    for wall in walls77:
        w_id = wall["id"]
        angle_mean = float(wall.get("angle_mean", 0) or 0)
        angle_std = float(wall.get("angle_std", 0) or 0)
        density = float(wall.get("density", 0) or 0)
        lw_mean = float(wall.get("lw_mean", 0) or 0)
        bbox = wall_bbox(wall, k)
        rows.append({
            "id": w_id, "mm": wall["mm"], "orient": wall["orient"], "c": wall["c"],
            "a": wall["a"], "b": wall["b"], "angle_mean": angle_mean, "angle_std": angle_std,
            "density": density, "lw_mean": lw_mean, "x0": round(bbox[0], 2), "y0": round(bbox[1], 2),
            "x1": round(bbox[2], 2), "y1": round(bbox[3], 2),
        })
    csv_path = OUT / "walls_hybrid" / "fasad_77_walls.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "mm", "orient", "c", "a", "b", "angle_mean", "angle_std", "density", "lw_mean", "x0", "y0", "x1", "y1"])
        writer.writeheader()
        writer.writerows(rows)
    return csv_path


def save_csv_summary(walls77):
    import collections
    mm_counts = collections.Counter(w["mm"] for w in walls77)
    orient_counts = {"v": 0, "h": 0}
    for w in walls77:
        orient_counts[w["orient"]] = orient_counts.get(w["orient"], 0) + 1
    angles = [float(w.get("angle_mean", 0) or 0) for w in walls77]
    stds = [float(w.get("angle_std", 0) or 0) for w in walls77]
    densities = [float(w.get("density", 0) or 0) for w in walls77]
    lws = [float(w.get("lw_mean", 0) or 0) for w in walls77]
    rows = [("total", len(walls77))]
    for mm_val, count in sorted(mm_counts.items()):
        rows.append((f"by_mm_{mm_val}", count))
    rows.append(("by_orient_v", orient_counts.get("v", 0)))
    rows.append(("by_orient_h", orient_counts.get("h", 0)))
    rows.append(("avg_angle", f"{sum(angles)/len(angles):.1f}"))
    rows.append(("avg_std", f"{sum(stds)/len(stds):.1f}"))
    rows.append(("avg_density", f"{sum(densities)/len(densities):.2e}"))
    rows.append(("avg_lw", f"{sum(lws)/len(lws):.2f}"))
    with open(SUMMARY_PATH, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerows(rows)
    return SUMMARY_PATH


def main():
    walls77 = load_fasad_77(CSV_PATH)
    print(f"Loaded {len(walls77)} fasad walls")
    with pdfplumber.open(pdf_path()) as pdf:
        page = pdf.pages[0]
    page_png = OUT / "page.png"
    assert page_png.exists(), "out/page.png not found"
    im = Image.open(page_png)
    sx = im.width / page.width
    print(f"Scale sx: {sx}")
    all_walls = json.loads(Path("out/walls_v1.0.json").read_text(encoding="utf-8"))
    k = mm_per_pt(cfg())
    all_walls_bboxes = {w["id"]: wall_bbox(w, k) for w in all_walls}
    items = build_items(walls77, page_png, all_walls_bboxes, sx)
    build_static_page(items, HTML_PATH)
    save_csv_walls(walls77, sx)
    save_csv_summary(walls77)
    import collections
    mm_counts = collections.Counter(w["mm"] for w in walls77)
    orient_counts = {"v": 0, "h": 0}
    for w in walls77:
        orient_counts[w["orient"]] = orient_counts.get(w["orient"], 0) + 1
    angles = [float(w.get("angle_mean", 0) or 0) for w in walls77]
    stds = [float(w.get("angle_std", 0) or 0) for w in walls77]
    densities = [float(w.get("density", 0) or 0) for w in walls77]
    lws = [float(w.get("lw_mean", 0) or 0) for w in walls77]
    print(f"Counts by_mm: {dict(mm_counts)}")
    print(f"Counts by_orient: v={orient_counts['v']}, h={orient_counts['h']}")
    print(f"Avg angle: {sum(angles)/len(angles):.1f}, std: {sum(stds)/len(stds):.1f}")
    print(f"Avg density: {sum(densities)/len(densities):.2e}, avg lw: {sum(lws)/len(lws):.2f}")
    print(f"HTML: {HTML_PATH}")
    print(f"Crop count: {len(list(OUT.glob('crop_*.png')))}")


if __name__ == "__main__":
    main()
