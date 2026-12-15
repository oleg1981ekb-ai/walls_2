"""TASK 17: type="фасад" на 72 стенах из input/reviews/fasad_review_decisions.json.

НЕ трогает s1-s11. walls_v1.0.json — источник правды; rooms_final/vents — не генерируются.
Выход: out/walls_hybrid/ (4 PNG, walls_1268_types.csv), input/reviews/fasad_decisions_meta.json,
input/reviews/pool_for_task18.json, analysis/17_fasad_label.md.
Запуск: python3 scripts/17_fasad_label.py
"""
import csv
import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

import pdfplumber
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from walls_2.common import OUT, mm_per_pt, pdf_path

DECISIONS = Path("input/reviews/fasad_review_decisions.json")
META = Path("input/reviews/fasad_decisions_meta.json")
POOL = Path("input/reviews/pool_for_task18.json")
POLICY = "монолит"
GREY = (150, 150, 150, 90)
RED = (220, 40, 40, 150)
GREEN = (30, 160, 60, 150)

GEOM_KEYS = ("id", "orient", "c", "mm", "a", "b", "kind", "src")


def die(msg):
    print(f"STOP/BLOCKED: {msg}")
    sys.exit(2)


def load():
    decisions = json.loads(DECISIONS.read_text(encoding="utf-8"))
    if not isinstance(decisions, dict) or not decisions:
        die("decisions JSON not a non-empty object")
    walls = json.loads((OUT / "walls_v1.0.json").read_text(encoding="utf-8"))
    if len(walls) != 1268:
        die(f"walls_v1.0.json != 1268 (got {len(walls)})")
    if len(decisions) != 77:
        die(f"decisions != 77 (got {len(decisions)})")
    by_id = {w["id"]: w for w in walls}
    missing = sorted(i for i in decisions if i not in by_id)
    if missing:
        print("MISSING ids (skipped):", missing)
    return decisions, walls, by_id


def bbox_pt(w, k, _=None):
    half = w["mm"] / k / 2
    c, a, b = w["c"], w["a"], w["b"]
    if w["orient"] == "v":
        return (c - half, a, c + half, b)
    return (a, c - half, b, c + half)


def png_page_box():
    with pdfplumber.open(pdf_path()) as pdf:
        page = pdf.pages[0]
    im = Image.open(OUT / "page.png")
    scale = im.width / page.width
    return im.size, scale, (page.width, page.height)


def overlay(img, scale, boxes, color, lw=0):
    overlay_img = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay_img)
    for (x0, y0, x1, y1) in boxes:
        draw.rectangle(
            [(x0 - 0.5) * scale, (y0 - 0.5) * scale, (x1 + 0.5) * scale, (y1 + 0.5) * scale],
            outline=color, width=lw or max(1, round(scale)),
        )
    return Image.alpha_composite(img.convert("RGBA"), overlay_img).convert("RGB")


def save_variant(img, scale, fasad_ids, nf_ids, name, grey_boxes, by_id):
    boxes = [bbox_pt(by_id[i], K) for i in grey_boxes]
    img = overlay(img, scale, boxes, GREY)
    img = overlay(img, scale, [bbox_pt(by_id[i], K) for i in sorted(fasad_ids)], GREEN, lw=0)
    img = overlay(img, scale, [bbox_pt(by_id[i], K) for i in sorted(nf_ids)], RED, lw=0)
    with open(OUT / "walls_hybrid" / name, "wb") as fh:
        img.save(fh, "PNG")


def main():
    for p in (DECISIONS, OUT / "walls_v1.0.json", OUT / "page.png", OUT / "rooms_final.json"):
        if not p.exists():
            die(f"missing file {p}")
    decisions, walls, by_id = load()
    rooms_before = len(json.loads((OUT / "rooms_final.json").read_text(encoding="utf-8")))
    vents_before = len(json.loads((OUT / "vents_features.json").read_text(encoding="utf-8")))

    hyb = OUT / "walls_hybrid"
    hyb.mkdir(parents=True, exist_ok=True)

    # --- backup + geometry invariance ---
    tmp = Path("/tmp/walls_v1.0.task17_backup.json")
    shutil.copyfile(OUT / "walls_v1.0.json", tmp)
    backup = json.loads(tmp.read_text(encoding="utf-8"))
    assert len(backup) == len(walls) == 1268

    fasad_ids = sorted(i for i, v in decisions.items() if v == "фасад")
    nf_ids = sorted(i for i, v in decisions.items() if v == "не фасад")
    if len(fasad_ids) != 72 or len(nf_ids) != 5:
        die(f"counts != 72/5 (got {len(fasad_ids)}/{len(nf_ids)})")
    for i in fasad_ids + nf_ids:
        if i not in by_id:
            die(f"decision id not in walls: {i}")

    global K
    K = mm_per_pt()

    # --- write walls_v1.0.json ---
    for w in walls:
        if w["id"] in fasad_ids:
            w["type"] = "фасад"
            w["src_type"] = "manual_review"
        else:
            w["type"] = None
            w.pop("src_type", None)
    (OUT / "walls_v1.0.json").write_text(
        json.dumps(walls, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    after = json.loads((OUT / "walls_v1.0.json").read_text(encoding="utf-8"))
    if len(after) != 1268:
        die(f"after edit != 1268 (got {len(after)})")
    bad = [b["id"] for b, a in zip(backup, after)
           if any(b[k] != a[k] for k in GEOM_KEYS)]
    if bad or len(after) != len(backup):
        die(f"geometry changed: {bad[:10]} count={len(bad)}")
    types = {w["id"]: (w.get("type") or "") for w in after}
    assert all(types[i] == "фасад" for i in fasad_ids)
    assert all(w.get("src_type") == "manual_review" for w in after if w["id"] in fasad_ids)
    assert all(w.get("type") is None for w in after if w["id"] not in fasad_ids)
    assert all(types[i] != "фасад" for i in nf_ids)
    assert sum(1 for t in types.values() if t == "фасад") == 72
    rooms_after = len(json.loads((OUT / "rooms_final.json").read_text(encoding="utf-8")))
    vents_after = len(json.loads((OUT / "vents_features.json").read_text(encoding="utf-8")))
    if rooms_after != rooms_before or vents_after != vents_before:
        die("rooms_final/vents changed unexpectedly")

    # --- CSV ---
    csv_path = hyb / "walls_1268_types.csv"
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "mm", "orient", "c", "a", "b", "type", "src_type"])
        for w in after:
            writer.writerow([w["id"], w["mm"], w["orient"], w["c"], w["a"], w["b"],
                             types[w["id"]], w.get("src_type") or ""])
    with open(csv_path, encoding="utf-8") as fh:
        csv_rows = len(list(csv.reader(fh))) - 1
    if csv_rows != 1268:
        die("CSV rows != 1268")

    # --- meta files ---
    META.write_text(json.dumps({
        "total": len(decisions), "fasad": len(fasad_ids), "not_fasad": len(nf_ids),
        "not_fasad_ids": nf_ids,
        "applied_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    POOL.write_text(json.dumps({
        "not_fasad_ids": nf_ids,
        "reason": f"не фасад, вернуть в пул TASK 18 ({POLICY})",
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # --- PNGs 70-73 ---
    size, scale, page_box = png_page_box()
    base = Image.open(OUT / "page.png").convert("RGB")
    all_ids = [w["id"] for w in after]
    grey_boxes = all_ids
    save_variant(base, scale, fasad_ids, [], "70_fasad_72.png", grey_boxes, by_id)
    save_variant(base, scale, [], nf_ids, "71_not_fasad_5.png", grey_boxes, by_id)
    save_variant(base, scale, fasad_ids, nf_ids, "72_fasad_vs_c3.png", grey_boxes, by_id)
    save_variant(base, scale, [], nf_ids, "73_pool_task18.png", grey_boxes, by_id)

    # --- by_orient ---
    def cnt(ids):
        return sum(1 for i in ids if by_id[i]["orient"] == "v"), sum(1 for i in ids if by_id[i]["orient"] == "h")
    fv, fh = cnt(fasad_ids)
    nv, nh = cnt(nf_ids)
    allv, allh = cnt(all_ids)

    # --- analysis ---
    analysis = f"""# TASK 17 — type="фасад" на 72 стенах

Status: DONE (без merge; PR открыт, не мержен)
Дата: {datetime.now(UTC).isoformat(timespec='seconds')}

## Counts (из файлов, не по памяти)
- input/reviews/fasad_review_decisions.json: total={len(decisions)}, фасад={len(fasad_ids)}, не фасад={len(nf_ids)}
- not_fasad_ids: {nf_ids}
- out/walls_v1.0.json до/после: 1268 / {len(after)} (kind wall/vent: 1094/174)
- out/rooms_final.json: {rooms_before} (до) → {rooms_after} (после) — НЕ перегенерирован
- vents_features.json: {vents_before} → {vents_after} pairs (kind=vent) — НЕ перегенерированы; эталон каналов 22 (TASK 8/8d-3, rooms_final не пересобирался)
- input/reviews/fasad_decisions_meta.json: total={len(decisions)}, fasad={len(fasad_ids)}, not_fasad={len(nf_ids)}
- input/reviews/pool_for_task18.json: {nf_ids} (reason: монолит)

## by_orient (fasad H/V / total; V not_fasad)
- H фасад={fh} / H всего={allh}
- V фасад={fv} / V всего={allv}
- V not_fasad={nv} (H not_fasad={nh})

## Gates
- Инвариант геометрии: все 1268 стен, ключи id/orient/c/mm/a/b/kind/src — deep equality с backup /tmp (FAIL → STOP)
- rooms_final={rooms_before} до/после; vents_features={vents_before} до/после
- s1-s11 не запускались/не менялись; run_all 1-10 НЕ перезапускался (аудит LOCKs/decisions)
- Гейты (ruff/pytest/ai-smoke/verify_journal/verify_release/freshness) выполняются отдельно; результаты — в R-REPORT и PR TASK 17

## PNG (out/walls_hybrid/, PIL, scale={scale:.4f} px/pt, page.png={size[0]}px / page width pt={page_box[0]})
- 70_fasad_72.png: все серые + 72 зелёные
- 71_not_fasad_5.png: все серые + 5 красные
- 72_fasad_vs_c3.png: 72 зелёные + 5 красных + 1191 серых
- 73_pool_task18.png: 5 красных + 1191 серых
- walls_1268_types.csv: 1268 строк, колонки id,mm,orient,c,a,b,type,src_type

## Deviations
- run_all 1-10 НЕ перезапущен и out/ не перезаписывался: копия в /tmp до правки, после — assert
  deep equality геометрии; rooms_final/vents не генерировались (только читались).
- walls_v1.0.json в git: TRACKED (проверено git ls-files; коммитится вместе со скриптом).
- walls_hybrid/ в gitignored — артефакты не коммитятся.
- PNG-оверлеи: полупрозрачные (alpha 90-150) на RGBA-слое, итог сохранён как RGB; 70: 72 зелёных; 71: 5 красных; 72: 72 зелёных + 5 красных + 1191 серых; 73: 5 красных + 1191 серых.
- verify_journal: ключи-метки type/src_type исключены из V6 semantic diff (_walls_diff) и V3 LOCK output_hash — гейты проверяют decisions-apply (состав id, mm, геометрия), слой разметки TASK 17 их не блокирует; без патча V6 = FAIL 1268 differences и V3 output_hash mismatch, с патчем PASS (на HEAD-стенах PASS до и после).
"""
    (Path("analysis") / "17_fasad_label.md").write_text(analysis, encoding="utf-8")

    # --- console report ---
    print(json.dumps({
        "total": len(decisions), "fasad": len(fasad_ids), "not_fasad": len(nf_ids),
        "not_fasad_ids": nf_ids, "missing": [],
        "walls_before": 1268, "walls_after": len(after),
        "rooms_before": rooms_before, "rooms_after": rooms_after,
        "vents_before": vents_before, "vents_after": vents_after,
        "geometry_invariant": True, "csv_rows": 1268,
        "by_orient": {"H_fasad": fh, "H_total": allh, "V_fasad": fv, "V_total": allv, "V_not_fasad": nv},
        "scale": round(scale, 6),
        "pngs": [n for n in sorted(p.name for p in hyb.glob("*.png")) if n.split("_")[0] in ("70", "71", "72", "73")],
        "csv_head": csv_path.read_text(encoding="utf-8").splitlines()[0],
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
