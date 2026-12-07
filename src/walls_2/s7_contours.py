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
    # stair split: region >40 м² с внутренней стеной насквозь → 2 части
    def wall_through(region, w):
        x1, y1, x2, y2 = region["bbox"]
        if w["orient"] == "v":
            if not (x1 <= w["c"] <= x2):
                return False
            room_h = y2 - y1
            wall_h = w["b"] - w["a"]
            return wall_h >= 0.5 * room_h
        else:
            if not (y1 <= w["c"] <= y2):
                return False
            room_w = x2 - x1
            wall_w = w["b"] - w["a"]
            return wall_w >= 0.5 * room_w

    def pick_splitter(region, walls):
        """Выбрать самую длинную внутреннюю стену, пересекающую region (не по краю)."""
        x1, y1, x2, y2 = region["bbox"]
        best, best_span = None, 0.0
        for w in walls:
            if w["kind"] != "wall":
                continue
            if not wall_through(region, w):
                continue
            # стена не должна быть на краю bbox (иначе это внешняя стена)
            if w["orient"] == "v":
                if abs(w["c"] - x1) < 10 or abs(w["c"] - x2) < 10:
                    continue
                span = w["b"] - w["a"]
            else:
                if abs(w["c"] - y1) < 10 or abs(w["c"] - y2) < 10:
                    continue
                span = w["b"] - w["a"]
            if span > best_span:
                best, best_span = w, span
        return best

    split_rooms = []
    split_done = 0
    for r in rooms:
        if r["area_m2"] <= 40:
            split_rooms.append(r)
            continue
        splitter = pick_splitter(r, walls)
        if splitter is None:
            r["split_attempted"] = True
            split_rooms.append(r)
            continue
        m_full = (lab == r["region"]).astype(np.uint8)
        x1_pt, y1_pt, x2_pt, y2_pt = r["bbox"]
        if splitter["orient"] == "v":
            cx_pt = splitter["c"]
            cx_px = round((cx_pt - x0) * K)
            parts = [("left", m_full[:, :cx_px]), ("right", m_full[:, cx_px:])]
        else:
            cy_pt = splitter["c"]
            cy_px = round((cy_pt - y0) * K)
            parts = [("top", m_full[:cy_px, :]), ("bottom", m_full[cy_px:, :])]
        made = []
        for side, pm in parts:
            if pm.sum() < c["contours"]["min_region_area_pt2"] * K ** 2 / 10:
                continue
            n2, lab2, st2, _ = cv2.connectedComponentsWithStats(pm, connectivity=4)
            big = None
            for j2 in range(1, n2):
                if st2[j2, cv2.CC_STAT_AREA] > (st2[big, cv2.CC_STAT_AREA] if big else 0):
                    big = j2
            if big is None:
                continue
            sm = (lab2 == big).astype(np.uint8)
            ys_, xs_ = np.where(sm > 0)
            area_pt2 = st2[big, cv2.CC_STAT_AREA] / K ** 2
            area_m2 = round(area_pt2 * k * k / 1e6, 2)
            if side == "left":
                bbox = [x1_pt, y1_pt, cx_pt, y2_pt]
            elif side == "right":
                bbox = [cx_pt, y1_pt, x2_pt, y2_pt]
            elif side == "top":
                bbox = [x1_pt, y1_pt, x2_pt, cy_pt]
            else:
                bbox = [x1_pt, cy_pt, x2_pt, y2_pt]
            bw, bh = xs_.max() - xs_.min(), ys_.max() - ys_.min()
            made.append({
                "id": f"{r['id']}{side[0]}", "region": r["region"], "area_m2": area_m2,
                "bbox": [round(b / K + x0, 1) for b in bbox],
                "pole": [round(xs_.mean() / K + x0, 1), round(ys_.mean() / K + y0, 1)],
                "polygon": r["polygon"],   # inherited — sufficient for report
                "fragment": bool(min(bw, bh) < 8),
                "split_from": r["id"],
            })
        if made:
            split_rooms.extend(made)
            split_done += 1
        else:
            r["split_attempted"] = True
            split_rooms.append(r)
    rooms = split_rooms
    # add vent pseudo-rooms (shafts/vent-channels)
    for idx, v in enumerate([w for w in walls if w["kind"] == "vent"], 1):
        half = v["mm"] / k / 2 + 0.3
        if v["orient"] == "v":
            vx1, vy1 = px(v["c"] - half, v["a"])
            vx2, vy2 = px(v["c"] + half, v["b"])
        else:
            vx1, vy1 = px(v["a"], v["c"] - half)
            vx2, vy2 = px(v["b"], v["c"] + half)
        vx1 = round(vx1 / K + x0, 1)
        vx2 = round(vx2 / K + x0, 1)
        vy1 = round(vy1 / K + y0, 1)
        vy2 = round(vy2 / K + y0, 1)
        area_m2 = round(v["mm"] * (v["b"] - v["a"]) / 1e6, 3)
        rooms.append({
            "id": f"V{idx:03d}", "region": 0, "area_m2": area_m2,
            "bbox": [vx1, vy1, vx2, vy2],
            "pole": [(vx1 + vx2) / 2, (vy1 + vy2) / 2],
            "polygon": [[vx1, vy1], [vx2, vy1], [vx2, vy2], [vx1, vy2]],
            "fragment": False,
            "vent_origin": True,
        })
    np.save(OUT / "regions.npy", lab)
    jsave("rooms_contours.json", rooms)
    frag = sum(1 for r in rooms if r["fragment"])
    journal("contours", stage=4, rooms=len(rooms), fragments=frag, closed_openings=closed, stair_split=split_done)
    print(f"Этап 7: областей {len(rooms)} (обломков-полос {frag}), закрыто проёмов {closed}, split={split_done}")


if __name__ == "__main__":
    import sys
    run(sys.argv[1] if len(sys.argv) > 1 else "walls_v1.0.json")
