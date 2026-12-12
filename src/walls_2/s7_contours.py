"""Этап 7. Контуры помещений: заливка свободных областей между стенами v1.0.
Проёмы закрываются по результатам этапа 6 (кроме широких разрывов без отметки: это открытые проходы).
Результат: out/rooms_contours.json и out/regions.npy (карта областей).
TASK 8d-3: сюда же добавляются 16 вентблоков grid-detection (src=vent_grid, V001–V016)
и out/vent_extra.json (Medium 9 + Exception G-01 для листов Excel в s10)."""
import cv2
import numpy as np

from walls_2.common import OUT, cfg, jload, journal, jsave, mm_per_pt

K = 2  # пикселей на pt

# --- TASK 8d-3: вентблоки grid-detection (scripts/8d3_pre_D.py, grids_D.csv) ---
# 35 гридов (linewidth>=0.48, шаг 100-400мм, >=4 intersections); bbox в pt.
VENT_GRIDS = [
    {"id": "G-01", "bbox": [855.8, 471.1, 883.0, 504.7], "v_count": 3, "h_count": 6, "intersections": 10, "matched_room_id": "R033", "matched_room_type": "Прихожая", "distance_mm": 0},
    {"id": "G-02", "bbox": [809.5, 559.4, 851.3, 569.5], "v_count": 4, "h_count": 2, "intersections": 8, "matched_room_id": "R044", "matched_room_type": "Гостиничный номер", "distance_mm": 54},
    {"id": "G-03", "bbox": [1255.9, 425.5, 1286.6, 453.8], "v_count": 3, "h_count": 4, "intersections": 8, "matched_room_id": "R036l", "matched_room_type": "Лестница", "distance_mm": 0},
    {"id": "G-04", "bbox": [1856.4, 372.0, 1914.0, 423.8], "v_count": 4, "h_count": 3, "intersections": 7, "matched_room_id": "R016", "matched_room_type": "Гостиничный номер", "distance_mm": 0},
    {"id": "G-05", "bbox": [814.8, 372.0, 856.6, 380.9], "v_count": 3, "h_count": 2, "intersections": 6, "matched_room_id": "R025", "matched_room_type": "Санузел", "distance_mm": 56},
    {"id": "G-06", "bbox": [1016.9, 370.6, 1053.8, 380.9], "v_count": 3, "h_count": 2, "intersections": 6, "matched_room_id": "R027", "matched_room_type": "Санузел", "distance_mm": 56},
    {"id": "G-07", "bbox": [1309.0, 370.6, 1338.2, 401.8], "v_count": 3, "h_count": 3, "intersections": 6, "matched_room_id": "R003", "matched_room_type": "Гостиничный номер", "distance_mm": 0},
    {"id": "G-08", "bbox": [1899.8, 370.6, 1937.5, 380.9], "v_count": 3, "h_count": 2, "intersections": 6, "matched_room_id": "R020", "matched_room_type": "Санузел", "distance_mm": 56},
    {"id": "G-09", "bbox": [1899.8, 541.0, 1937.5, 549.8], "v_count": 3, "h_count": 2, "intersections": 6, "matched_room_id": "R050", "matched_room_type": "Гостиничный номер", "distance_mm": 62},
    {"id": "G-10", "bbox": [758.2, 425.5, 779.3, 453.8], "v_count": 3, "h_count": 3, "intersections": 5, "matched_room_id": "R001", "matched_room_type": "Коридор", "distance_mm": 0},
    {"id": "G-11", "bbox": [799.4, 481.4, 827.8, 515.5], "v_count": 2, "h_count": 3, "intersections": 5, "matched_room_id": "R033", "matched_room_type": "Прихожая", "distance_mm": 0},
    {"id": "G-12", "bbox": [1243.7, 372.0, 1301.5, 414.2], "v_count": 2, "h_count": 3, "intersections": 5, "matched_room_id": "R018", "matched_room_type": "Санузел", "distance_mm": 0},
    {"id": "G-13", "bbox": [1598.2, 546.0, 1636.6, 565.0], "v_count": 3, "h_count": 2, "intersections": 5, "matched_room_id": "R054", "matched_room_type": "Санузел", "distance_mm": 0},
    {"id": "G-14", "bbox": [1645.0, 541.0, 1710.0, 579.1], "v_count": 2, "h_count": 4, "intersections": 5, "matched_room_id": "R048", "matched_room_type": "Гостиничный номер", "distance_mm": 0},
    {"id": "G-15", "bbox": [1855.9, 541.0, 1914.0, 579.8], "v_count": 3, "h_count": 3, "intersections": 5, "matched_room_id": "R049", "matched_room_type": "Гостиничный номер", "distance_mm": 0},
    {"id": "G-16", "bbox": [2084.9, 425.5, 2109.4, 453.8], "v_count": 4, "h_count": 2, "intersections": 5, "matched_room_id": "R032", "matched_room_type": "Прихожая", "distance_mm": 0},
    {"id": "G-17", "bbox": [576.2, 372.0, 613.7, 433.2], "v_count": 2, "h_count": 3, "intersections": 4, "matched_room_id": "R001", "matched_room_type": "Коридор", "distance_mm": 0},
    {"id": "G-18", "bbox": [837.1, 543.8, 890.9, 568.1], "v_count": 2, "h_count": 4, "intersections": 4, "matched_room_id": "R042", "matched_room_type": "Гостиничный номер", "distance_mm": 0},
    {"id": "G-19", "bbox": [842.4, 372.0, 889.4, 379.4], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R008", "matched_room_type": "Коридор", "distance_mm": 106},
    {"id": "G-20", "bbox": [981.6, 541.0, 1018.3, 548.4], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R045", "matched_room_type": "Гостиничный номер", "distance_mm": 93},
    {"id": "G-21", "bbox": [996.2, 372.0, 1031.0, 397.4], "v_count": 2, "h_count": 3, "intersections": 4, "matched_room_id": "R010", "matched_room_type": "Гостиничный номер", "distance_mm": 0},
    {"id": "G-22", "bbox": [1039.7, 372.0, 1097.8, 379.4], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R027", "matched_room_type": "Санузел", "distance_mm": 109},
    {"id": "G-23", "bbox": [1050.2, 471.1, 1072.1, 494.6], "v_count": 3, "h_count": 2, "intersections": 4, "matched_room_id": "R035", "matched_room_type": "Прихожая", "distance_mm": 0},
    {"id": "G-24", "bbox": [1083.6, 370.6, 1121.0, 380.9], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R028", "matched_room_type": "Санузел", "distance_mm": 56},
    {"id": "G-25", "bbox": [1216.8, 541.0, 1253.5, 548.4], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R053", "matched_room_type": "Санузел", "distance_mm": 106},
    {"id": "G-26", "bbox": [1249.4, 471.1, 1294.8, 512.6], "v_count": 4, "h_count": 3, "intersections": 4, "matched_room_id": "R036l", "matched_room_type": "Лестница", "distance_mm": 0},
    {"id": "G-27", "bbox": [1287.4, 370.6, 1325.5, 380.9], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R018", "matched_room_type": "Санузел", "distance_mm": 56},
    {"id": "G-28", "bbox": [1491.1, 372.0, 1528.1, 379.4], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R013", "matched_room_type": "Прихожая", "distance_mm": 107},
    {"id": "G-29", "bbox": [1513.9, 370.6, 1532.9, 380.9], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R019", "matched_room_type": "Санузел", "distance_mm": 56},
    {"id": "G-30", "bbox": [1622.4, 550.8, 1659.1, 561.1], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R054", "matched_room_type": "Санузел", "distance_mm": 63},
    {"id": "G-31", "bbox": [1861.7, 487.9, 1888.3, 509.5], "v_count": 3, "h_count": 3, "intersections": 4, "matched_room_id": "R049", "matched_room_type": "Гостиничный номер", "distance_mm": 0},
    {"id": "G-32", "bbox": [1922.6, 365.5, 1960.3, 400.3], "v_count": 2, "h_count": 3, "intersections": 4, "matched_room_id": "R005", "matched_room_type": "Гостиничный номер", "distance_mm": 0},
    {"id": "G-33", "bbox": [2037.4, 372.0, 2074.1, 379.4], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R006", "matched_room_type": "Гостиничный номер", "distance_mm": 93},
    {"id": "G-34", "bbox": [2037.4, 539.5, 2074.1, 549.8], "v_count": 2, "h_count": 2, "intersections": 4, "matched_room_id": "R057", "matched_room_type": "Санузел", "distance_mm": 53},
    {"id": "G-35", "bbox": [2084.9, 471.1, 2109.4, 494.6], "v_count": 3, "h_count": 2, "intersections": 4, "matched_room_id": "R032", "matched_room_type": "Прихожая", "distance_mm": 0},
]

# Близость к санузлам (bathrooms_audit_D.csv, полоса 500мм); MISSING R024/R043 отсутствуют.
BATHROOM_GRIDS = {
    "R017": ["G-17"], "R018": ["G-07", "G-12", "G-27"], "R019": ["G-28", "G-29"],
    "R020": ["G-04", "G-08", "G-32"], "R021": ["G-07", "G-27"], "R022": ["G-28", "G-29"],
    "R025": ["G-05", "G-19"], "R026": ["G-05", "G-19"], "R027": ["G-06", "G-21", "G-22"],
    "R028": ["G-22", "G-24"], "R029": ["G-03", "G-12"], "R053": ["G-25", "G-26"],
    "R054": ["G-13", "G-14", "G-30"], "R055": ["G-14"], "R056": ["G-09", "G-15", "G-31"],
    "R057": ["G-34"],
}


def select_main_vents():
    """16 санузлов с has_vent → по 1 гриду (Option A: 1 grid = 1 вентблок):
    неиспользованные гриды первыми, внутри — max intersections (тай-брейк: меньший id)."""
    by_id = {g["id"]: g for g in VENT_GRIDS}
    used, picked = set(), []
    for bath, gids in BATHROOM_GRIDS.items():
        cand = [by_id[g] for g in gids]
        fresh = [g for g in cand if g["id"] not in used] or cand
        g = min(fresh, key=lambda x: (-x["intersections"], x["id"]))
        used.add(g["id"])
        picked.append({**g, "selected_for": bath})
    return picked


def add_vent_rooms(vent_grids, rooms, k=None):
    """TASK 8d-3: добавляет vent rooms (type=Вентканал, src=vent_grid) в rooms_contours,
    существующие помещения не трогает."""
    if k is None:
        k = mm_per_pt(cfg())
    for n, g in enumerate(vent_grids, 1):
        x0, y0, x1, y1 = g["bbox"]
        rooms.append({
            "id": f"V{n:03d}", "region": -1,
            "area_m2": round((x1 - x0) * (y1 - y0) * k * k / 1e6, 2),
            "bbox": [x0, y0, x1, y1],
            "pole": [round((x0 + x1) / 2, 1), round((y0 + y1) / 2, 1)],
            "polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]],
            "fragment": False,
            "type": "Вентканал", "confidence": "средняя", "src": "vent_grid",
            "matched_room_id": g["selected_for"], "grid_id": g["id"],
            "grid_matched_room_id": g["matched_room_id"],
            "why": [f"grid {g['v_count']}V×{g['h_count']}H, {g['intersections']} intersections",
                    f"matched {g['selected_for']}"],
        })
    return rooms


def vent_extra_rooms(main_grids, k=None):
    """Листы Excel вне rooms_final: Medium = matched Коридор/Прихожая (только новые:
    не в main и не G-01, TASK 8d-3-fix), Exception = G-01 (1)."""
    if k is None:
        k = mm_per_pt(cfg())
    main_for = {g["id"]: g["selected_for"] for g in main_grids}

    def pseudo(g, rtype, conf, note):
        x0, y0, x1, y1 = g["bbox"]
        why = [f"grid {g['id']} {g['v_count']}V×{g['h_count']}H, {g['intersections']} intersections",
               f"matched {g['matched_room_id']} ({g['matched_room_type']})", note]
        if g["id"] in main_for:
            why.append(f"также выбран вентблоком для {main_for[g['id']]} (основной лист)")
        return {"no": g["id"], "type": rtype, "area_m2": round((x1 - x0) * (y1 - y0) * k * k / 1e6, 2),
                "confidence": conf, "verified": False, "why": why}

    medium = [pseudo(g, g["matched_room_type"], "средняя", "Medium Type B — проверить")
              for g in VENT_GRIDS if g["matched_room_type"] in ("Коридор", "Прихожая")
              and g["id"] not in main_for and g["id"] != "G-01"]   # TASK 8d-3-fix: только новые
    exception = [pseudo(g, "Вентканал (exception)", "низкая", "Exception G-01 — проверить вручную (mix размеров)")
                 for g in VENT_GRIDS if g["id"] == "G-01"]
    return {"medium": medium, "exception": exception}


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
            aspect = max(bw, bh) / max(1, min(bw, bh))
            rtype = "Коридор" if aspect > 3 else ("Лестница" if aspect < 2 else "не определён")
            made.append({
                "id": f"{r['id']}{side[0]}", "region": r["region"], "area_m2": area_m2,
                "bbox": [round(b / K + x0, 1) for b in bbox],
                "pole": [round(xs_.mean() / K + x0, 1), round(ys_.mean() / K + y0, 1)],
                "polygon": r["polygon"],   # inherited — sufficient for report
                "fragment": bool(min(bw, bh) < 8),
                "split_from": r["id"],
                "type": rtype,
                "confidence": "средняя",
            })
        if made:
            split_rooms.extend(made)
            split_done += 1
        else:
            r["split_attempted"] = True
            split_rooms.append(r)
    rooms = split_rooms
    main_vents = select_main_vents()                       # TASK 8d-3: 16 вентблоков
    rooms = add_vent_rooms(main_vents, rooms, k)
    np.save(OUT / "regions.npy", lab)
    jsave("rooms_contours.json", rooms)
    jsave("vent_extra.json", vent_extra_rooms(main_vents, k))
    frag = sum(1 for r in rooms if r["fragment"])
    journal("contours", stage=4, rooms=len(rooms), fragments=frag, closed_openings=closed,
            stair_split=split_done, vent_rooms=len(main_vents))
    print(f"Этап 7: областей {len(rooms)} (обломков-полос {frag}), закрыто проёмов {closed}, "
          f"split={split_done}, вентблоков {len(main_vents)}")


if __name__ == "__main__":
    import sys
    run(sys.argv[1] if len(sys.argv) > 1 else "walls_v1.0.json")
