"""TASK 8a: диагностика 174 вент-кандидатов (kind=vent, 360 мм).
Не меняет out/*.json — только читает walls_v1.0.json и пишет
out/vents_features.json."""

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"

MM_PER_PT = 35.2   # из project.yaml


def enclosed(vent, walls):
    """Вентканал замкнут стенами с 4 сторон?"""
    found = 0
    orient = vent["orient"]
    side_offsets = [-vent["mm"]/2, +vent["mm"]/2]
    for side_offset in side_offsets:
        target_c = vent["c"] + side_offset
        for w in walls:
            if w.get("orient") != orient:
                continue
            if abs(w["c"] - target_c) > 0.6:
                continue
            if max(w["a"], vent["a"]) < min(w["b"], vent["b"]):
                found += 1
                break
    for end_pt in [vent["a"], vent["b"]]:
        for w in walls:
            if w.get("orient") == orient:
                continue
            if abs(w["c"] - end_pt) > 0.6:
                continue
            w_min, w_max = min(w["a"], w["b"]), max(w["a"], w["b"])
            if w_min < vent["c"] < w_max:
                found += 1
                break
    return found, found == 4


def nearest_bathroom(vent, rooms_typed):
    """Расстояние до ближайшего Санузла/Прихожией (м)."""
    cx = vent["c"] if vent["orient"] == "v" else (vent["a"] + vent["b"]) / 2
    cy = (vent["a"] + vent["b"]) / 2 if vent["orient"] == "v" else vent["c"]
    min_d = float('inf')
    for r in rooms_typed:
        if r["type"] not in ("Санузел", "Прихожая"):
            continue
        px, py = r["pole"]
        d_pt = ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
        d_mm = d_pt * MM_PER_PT
        min_d = min(min_d, d_mm / 1000)
    return round(min_d, 2) if min_d != float('inf') else None


def main():
    walls = json.loads((OUT / "walls_v1.0.json").read_text(encoding="utf-8"))
    vents = [w for w in walls if w.get("kind") == "vent"]
    print(f"vents (kind=vent, 360mm): {len(vents)}")

    features = []
    for v in vents:
        length_pt = v["b"] - v["a"]
        length_mm = length_pt * MM_PER_PT
        area_m2 = length_mm * v["mm"] / 1e6
        aspect = length_mm / max(1, v["mm"])
        features.append({
            "id": v["id"],
            "orient": v["orient"],
            "c": v["c"], "mm": v["mm"], "a": v["a"], "b": v["b"],
            "length_mm": round(length_mm, 1),
            "area_m2": round(area_m2, 4),
            "aspect": round(aspect, 2),
        })

    print("\n=== LENGTH (mm) ===")
    buckets = Counter(int(f["length_mm"] // 100 * 100) for f in features)
    for k in sorted(buckets):
        print(f"  {k}-{k+99}: {buckets[k]}")

    print("\n=== AREA (m2) ===")
    area_buckets = Counter(round(f["area_m2"], 1) for f in features)
    for k in sorted(area_buckets):
        print(f"  {k}: {area_buckets[k]}")

    print("\n=== ASPECT ===")
    asp_buckets = Counter(int(f["aspect"]) for f in features)
    for k in sorted(asp_buckets):
        print(f"  {k}-{k+1}: {asp_buckets[k]}")

    print("\n=== SUMMARY ===")
    lengths = [f["length_mm"] for f in features]
    areas = [f["area_m2"] for f in features]
    aspects = [f["aspect"] for f in features]
    print(f"length_mm: min={min(lengths):.0f} median={sorted(lengths)[len(lengths)//2]:.0f} max={max(lengths):.0f}")
    print(f"area_m2:   min={min(areas):.3f} median={sorted(areas)[len(areas)//2]:.3f} max={max(areas):.3f}")
    print(f"aspect:    min={min(aspects):.1f} median={sorted(aspects)[len(aspects)//2]:.1f} max={max(aspects):.1f}")

    (OUT / "vents_features.json").write_text(
        json.dumps(features, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nwrote: {OUT / 'vents_features.json'} ({len(features)} features)")


if __name__ == "__main__":
    main()