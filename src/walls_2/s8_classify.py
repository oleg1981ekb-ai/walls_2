"""Этап 8а. Классификация помещений по типам с указанием основания и уверенности.
Правила (все пороги в коде видны и меняются): санузел = небольшая площадь + вентблок рядом + проём марки 3;
коридор = длинная узкая область; лестница = проём марки 4 + плотность проёмов ≥0.3/м² + aspect ≥1.5 + площадь ≥8 м²
(TASK 11: не по счёту openings — порог по числу проёмов нестабилен между этажами);
номер = большая область с окном и т.д. Вентблоки grid-detection (src=vent_grid, TASK 8d-3)
не переопределяются: тип «Вентканал» сохраняется как есть.
Результат: out/rooms_typed.json. Каждому помещению записывается тип, причины и уверенность."""
import numpy as np

from walls_2.common import OUT, cfg, jload, journal, jsave, mm_per_pt

K = 2


def run():
    c = cfg()
    mm_per_pt(c)
    x0, y0, _, _ = c["sheet"]["plan_area_pt"]
    rooms = jload("rooms_contours.json")
    lab = np.load(OUT / "regions.npy")
    openings = jload("openings.json")
    vents = [w for w in jload("walls_v1.0.json") if w["kind"] == "vent"]

    def region_at(x, y):
        px, py = round((x - x0) * K), round((y - y0) * K)
        return {int(lab[yy, xx]) for yy in range(max(0, py - 5), min(lab.shape[0], py + 6))
                for xx in range(max(0, px - 5), min(lab.shape[1], px + 6)) if lab[yy, xx] > 0}

    touch, vent_in, neighbors = {}, {}, {}
    for o in openings:                                   # какие области касается каждый проём
        for r in region_at(o["x"], o["y"]):
            touch.setdefault(r, []).append(o)
    # граф смежности: соседние области через общие проёмы
    for r1, o_list in touch.items():
        nb = set()
        for o in o_list:
            for r2 in region_at(o["x"], o["y"]):
                if r2 != r1:
                    nb.add(r2)
        neighbors[r1] = nb
    for v in vents:
        mid = (v["a"] + v["b"]) / 2
        x, y = (v["c"], mid) if v["orient"] == "v" else (mid, v["c"])
        for r in region_at(x, y):
            vent_in[r] = vent_in.get(r, 0) + 1
    for r in rooms:
        if r.get("src") == "vent_grid":   # TASK 8d-3: grid-венты не переопределять
            r.update(type="Вентканал", confidence="средняя")
            continue
        if r["fragment"]:
            r.update(type="обломок", why=["узкая полоса менее 8 pt"], confidence="высокая")
            continue
        ops = touch.get(r["region"], [])
        marks = [o.get("mark") for o in ops if o.get("mark")]
        a = r["area_m2"]
        bw, bh = r["bbox"][2] - r["bbox"][0], r["bbox"][3] - r["bbox"][1]
        aspect = max(bw, bh) / max(1.0, min(bw, bh))
        why = [f"площадь {a} м2", f"проёмов {len(ops)}", f"марки {sorted(set(marks))}" if marks else "марок нет"]
        nv = vent_in.get(r["region"], 0)
        if nv:
            why.append(f"вентблоков рядом {nv}")
        t, conf = "не определён", "низкая"
        if 1.2 <= a <= 7 and nv and 3 in marks:
            t, conf = "Санузел", "высокая"
        elif 1.2 <= a <= 7 and (nv or 3 in marks):
            t, conf = "Санузел", "низкая"
        elif 4 in marks and a >= 8 and len(ops) / a >= 0.3 and aspect >= 1.5:
            # Лестница (TASK 11): марка 4 + плотность проёмов + вытянутость.
            # R036r: density 0.47/0.46, aspect 2.29 (page_004/page_006) — настоящая клетка.
            # R059 page_006: density 0.12 (2 проёма на 16.26 м²) — полоса, не клетка.
            t, conf = "Лестница", "средняя"
            why.append(f"плотность проёмов {len(ops) / a:.2f}/м2, aspect {aspect:.2f}")
        elif not r["fragment"] and a > 15 and len(ops) >= 4 and len(neighbors.get(r["region"], set())) >= 3 or aspect >= 5 and a >= 25:
            t, conf = "Коридор", "средняя"
        elif a >= 12 and any(m in (7, 8, 9) for m in marks):
            t, conf = "Гостиничный номер", "средняя"
        elif a >= 12:
            t, conf = "Гостиничный номер", "низкая"
        elif a < 12 and len(ops) >= 2 and not nv:
            t, conf = "Прихожая", "низкая"
        s7_type = r.get("type")
        r.update(type=t, why=why, confidence=conf)
        # split-части (TASK 11): уверенный s8-тип главнее s7 aspect-типа.
        # Раньше s7-тип затирал результат s8 безусловно — pixel-aspect части
        # флипал через порог 2.0 между этажами (R036r: Лестница→не определён).
        # s7-тип применяем только если s8 тип не определил.
        if r.get("split_from"):
            if s7_type and t == "не определён":
                r["type"] = s7_type
                r["confidence"] = "средняя"
            r["why"] = list(why) + [f"split из {r['split_from']}"]
    # split-группы (TASK 11): части одной исходной области — один тип клетки.
    # Если любая часть группы — Лестница, остальные части группы — тоже Лестница
    # (фрагмент 5.73 м² не проходит порог площади сам по себе).
    groups = {}
    for r in rooms:
        if r.get("split_from"):
            groups.setdefault(r["split_from"], []).append(r)
    for grp in groups.values():
        if any(x["type"] == "Лестница" for x in grp):
            for x in grp:
                if not x.get("fragment"):
                    x["type"] = "Лестница"
                    x["confidence"] = "средняя"
    jsave("rooms_typed.json", rooms)
    cnt = {}
    for r in rooms:
        cnt[r["type"]] = cnt.get(r["type"], 0) + 1
    low = sum(1 for r in rooms if r["confidence"] == "низкая")
    journal("classified", stage=5, **cnt)
    print(f"Этап 8а: {cnt}; низкая уверенность: {low}")
    # контрольная сверка счётчиков: санузлов должно быть столько же, сколько вентблоков с проёмом 3
    nb = cnt.get("Санузел", 0)
    marks3 = sum(1 for o in openings if o.get("mark") == 3)
    print(f"  сверка: санузлов {nb}, проёмов марки 3 {marks3}, вентблоков (kind=vent) {len(vents)}")


if __name__ == "__main__":
    run()
