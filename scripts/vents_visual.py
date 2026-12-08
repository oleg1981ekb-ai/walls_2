"""TASK 8a-fix: визуализация 174 вент-кандидатов + 19 с aspect<=1.0.
Генерирует out/vents_visual.png: 174 синих маркера + 19 красных для aspect<=1.0."""

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"

MM_PER_PT = 35.2


def main():
    walls = json.loads((OUT / "walls_v1.0.json").read_text(encoding="utf-8"))
    vents = [w for w in walls if w.get("kind") == "vent"]

    features = json.loads((OUT / "vents_features.json").read_text(encoding="utf-8"))

    # Create image 800x600 for the floor plan
    img = Image.new("RGB", (800, 600), "white")
    draw = ImageDraw.Draw(img)

    # Draw all 174 vents in blue
    for v in vents:
        x = int(v["c"] / 100 * 0.5)  # simple scaling
        y = int(600 - (v["a"] + v["b"]) / 2 / 100 * 0.5)
        r = 3
        if v["orient"] == "v":
            draw.rectangle([x-r, y-r, x+r, y+r], fill="blue")
        else:
            draw.rectangle([x-r, y-r, x+r, y+r], fill="blue")

    # Draw 19 candidates (aspect<=1.0) in red
    cand = [f for f in features if f["aspect"] <= 1.0]
    for f in cand:
        # Find the corresponding vent
        vent_id = f["id"]
        v = next((v for v in vents if v["id"] == vent_id), None)
        if v:
            x = int(v["c"] / 100 * 0.5)
            y = int(600 - (v["a"] + v["b"]) / 2 / 100 * 0.5)
            r = 5
            draw.rectangle([x-r, y-r, x+r, y+r], fill="red")
            # Label
            try:
                label_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 8)
            except Exception:  # noqa: BLE001
                label_font = ImageFont.load_default()
            draw.text([x+6, y-6], vent_id, fill="red", font=label_font)

    # Save
    img_path = OUT / "vents_visual.png"
    img.save(img_path, "PNG")
    print(f"Saved: {img_path} (174 blue + {len(cand)} red vents)")


if __name__ == "__main__":
    main()