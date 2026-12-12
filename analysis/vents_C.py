"""TASK 8d-1, подход C: кластеризация 174 kind=vent по близости центров < 500 мм
(union-find); кластер из >= 3 стен = вентблок.
Диагностика, production-код не меняет. Запуск: python3 analysis/vents_C.py"""
import json
from collections import Counter

import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from walls_2.common import OUT, cfg, jload, mm_per_pt, pdf_path

LINK_MM, MIN_SIZE = 500.0, 3


def main():
    c = cfg()
    k = mm_per_pt(c)
    link_pt = LINK_MM / k
    vents = [w for w in jload("walls_v1.0.json") if w["kind"] == "vent"]
    centers = [((w["c"], (w["a"] + w["b"]) / 2) if w["orient"] == "v" else ((w["a"] + w["b"]) / 2, w["c"]))
               for w in vents]
    parent = list(range(len(vents)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, (ax, ay) in enumerate(centers):
        for j in range(i + 1, len(vents)):
            bx, by = centers[j]
            if (ax - bx) ** 2 + (ay - by) ** 2 <= link_pt ** 2:
                parent[find(j)] = find(i)
    groups = {}
    for i in range(len(vents)):
        groups.setdefault(find(i), []).append(i)
    sizes = Counter(len(g) for g in groups.values())
    cand = []
    for g in groups.values():
        if len(g) < MIN_SIZE:
            continue
        xs = [centers[i][0] for i in g]
        ys = [centers[i][1] for i in g]
        cand.append({"members": [vents[i]["id"] for i in g], "size": len(g),
                     "bbox": [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)],
                     "center": [round(sum(xs) / len(xs), 1), round(sum(ys) / len(ys), 1)]})
    cand.sort(key=lambda t: t["center"])
    print(f"C: vents={len(vents)} clusters={len(groups)} sizes={dict(sorted(sizes.items()))} "
          f"count_C={len(cand)} (эталон ~22)")

    page = pdfplumber.open(pdf_path(c)).pages[0]
    img = Image.open(OUT / "page.png").convert("RGB")
    sx, sy = img.width / page.width, img.height / page.height
    dr = ImageDraw.Draw(img)
    for w in jload("walls_v1.0.json"):
        half = w["mm"] / k / 2
        r = ((w["c"] - half, w["a"], w["c"] + half, w["b"]) if w["orient"] == "v"
             else (w["a"], w["c"] - half, w["b"], w["c"] + half))
        col = (255, 127, 0) if w["kind"] == "vent" else (180, 180, 180)
        dr.rectangle([r[0] * sx, r[1] * sy, r[2] * sx, r[3] * sy], outline=col, width=1)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    for j, cd in enumerate(cand):
        bx0, by0, bx1, by1 = cd["bbox"]
        dr.rectangle([bx0 * sx, by0 * sy, bx1 * sx, by1 * sy], outline=(255, 0, 0), width=4)
        dr.text((bx0 * sx + 3, by0 * sy - 28), f"{j}:{cd['size']}", fill=(255, 0, 0), font=font)
    img.save(OUT / "vents_C.png")
    (OUT / "vents_C.json").write_text(json.dumps({"count": len(cand), "vents": len(vents),
                                                  "sizes": {str(s): n for s, n in sorted(sizes.items())},
                                                  "candidates": cand}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved out/vents_C.png, out/vents_C.json")


if __name__ == "__main__":
    main()
