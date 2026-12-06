"""Этап 7. Контуры помещений: заливка свободных областей между стенами v1.0.
Проёмы закрываются по результатам этапа 6 (кроме широких разрывов без отметки: это открытые проходы).
Результат: out/rooms_contours.json и out/regions.npy (карта областей)."""
import cv2
import numpy as np

from walls_2.common import OUT, cfg, jload, journal, jsave, mm_per_pt

K = 2  # пикселей на pt


def run(walls_file="walls_v1.0.json"):
    c = cfg()
    k = mm_per_pt(c)
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    walls = jload(walls_file)
    w_px, h_px = int((x1 - x0) * K), int((y1 - y0) * K)
    mask = np.zeros((h_px, w_px), np.uint8)

    def px(x, y):
        return round((x - x0) * K), round((y - y0) * K)

    for w in walls:                                   # стены и вентблоки
        half = w["mm"] / k / 2 + 0.3
        if w["orient"] == "v":
            cv2.rectangle(mask, px(w["c"] - half, w["a"]), px(w["c"] + half, w["b"]), 255, -1)
        else:
            cv2.rectangle(mask, px(w["a"], w["c"] - half), px(w["b"], w["c"] + half), 255, -1)
    closed = 0
    for o in jload("openings.json"):                  # закрываем проёмы мостиками
        if o["status"] == "широкий разрыв без отметки":
            continue
        half_gap = o["gap_mm"] / k / 2
        if o["orient"] == "v":
            cv2.line(mask, px(o["x"], o["y"] - half_gap), px(o["x"], o["y"] + half_gap), 255, 3)
        else:
            cv2.line(mask, px(o["x"] - half_gap, o["y"]), px(o["x"] + half_gap, o["y"]), 255, 3)
        closed += 1
    if c["contours"]["frame_around_plan"]:            # замкнуть периметр по крайним стенам
        xs = [w["c"] for w in walls if w["orient"] == "v"]
        ys = [w["c"] for w in walls if w["orient"] == "h"]
        cv2.rectangle(mask, px(min(xs) - 1, min(ys) - 1), px(max(xs) + 1, max(ys) + 1), 255, 3)
    d = c["contours"]["dilate_px"]
    mask = cv2.dilate(mask, np.ones((d, d), np.uint8))
    n, lab, stats, _cent = cv2.connectedComponentsWithStats((mask == 0).astype(np.uint8), connectivity=4)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])))
    dist = cv2.distanceTransform((lab > 0).astype(np.uint8), cv2.DIST_L2, 3)
    rooms = []
    for i in range(1, n):
        area = stats[i, cv2.CC_STAT_AREA] / K ** 2
        if i in border or area < c["contours"]["min_region_area_pt2"]:
            continue
        m = (lab == i).astype(np.uint8)
        ys_, xs_ = np.where(m > 0)
        dm = np.where(m > 0, dist, 0)
        py_, px_ = np.unravel_index(np.argmax(dm), dm.shape)          # самая просторная точка помещения
        cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        poly = cv2.approxPolyDP(max(cnts, key=cv2.contourArea), 2.0, True)[:, 0, :]
        bw, bh = (xs_.max() - xs_.min()) / K, (ys_.max() - ys_.min()) / K
        rooms.append({
            "id": f"R{len(rooms) + 1:03d}", "region": int(i), "area_m2": round(area * k * k / 1e6, 2),
            "bbox": [round(xs_.min() / K + x0, 1), round(ys_.min() / K + y0, 1), round(xs_.max() / K + x0, 1), round(ys_.max() / K + y0, 1)],
            "pole": [round(px_ / K + x0, 1), round(py_ / K + y0, 1)],
            "polygon": [[round(a / K + x0, 1), round(b / K + y0, 1)] for a, b in poly],
            "fragment": bool(min(bw, bh) < 8)})                            # узкая полоса: обломок, не помещение
    np.save(OUT / "regions.npy", lab)
    jsave("rooms_contours.json", rooms)
    frag = sum(1 for r in rooms if r["fragment"])
    journal("contours", stage=4, rooms=len(rooms), fragments=frag, closed_openings=closed)
    print(f"Этап 7: областей {len(rooms)} (обломков-полос {frag}), закрыто проёмов {closed}")


if __name__ == "__main__":
    import sys
    run(sys.argv[1] if len(sys.argv) > 1 else "walls_v1.0.json")
