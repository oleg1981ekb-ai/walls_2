"""Этап 11. Проверка по эталону: точность, полнота, F1. Для нового листа укажите свой etalon в project.yaml.
Помещение эталона считается найденным, если его точка лежит в области, где нет других помещений эталона."""
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from walls_2.common import OUT, cfg, jload, journal

K = 2


def run():
    c = cfg()
    et_path = c.get("etalon")
    if not et_path or not Path(et_path).is_file():
        print("Эталон не задан/не найден — проверка пропущена")
        return
    et = [r for r in json.load(open(et_path, encoding="utf-8"))["rooms"] if r["category"] != "Вентканал"]
    lab = np.load(OUT / "regions.npy")
    rooms = [r for r in jload("rooms_contours.json") if not r["fragment"]]
    x0, y0, _, _ = c["sheet"]["plan_area_pt"]

    def at(x, y, rad=8):
        px, py = round((x - x0) * K), round((y - y0) * K)
        for r in range(rad * K):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) == r and 0 <= py + dy < lab.shape[0] and 0 <= px + dx < lab.shape[1] and lab[py + dy, px + dx] > 0:
                        return int(lab[py + dy, px + dx])
        return 0

    inside = defaultdict(list)
    for e in et:
        inside[at(e["x"], e["y"])].append(e["key"])
    ids = {r["region"] for r in rooms}
    tp = sum(1 for reg, ks in inside.items() if reg in ids and len(ks) == 1)
    merged = sum(len(ks) for reg, ks in inside.items() if reg in ids and len(ks) > 1)
    missed = sum(len(ks) for reg, ks in inside.items() if reg not in ids)
    fp = sum(1 for r in rooms if r["region"] not in inside and r["area_m2"] * 1e6 / c["sheet"]["mm_per_pt"] ** 2 >= 400)
    nm = sum(1 for reg, ks in inside.items() if reg in ids and len(ks) > 1)
    prec = tp / max(1, tp + fp + nm)
    rec = tp / len(et)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)
    journal("validated", tp=tp, merged=merged, missed=missed, fp=fp, f1=round(f1, 3))
    print(f"Этап 11: эталон {len(et)}; верно {tp}, слито {merged}, пропущено {missed}, лишних областей {fp}")
    print(f"  точность {prec:.2f}, полнота {rec:.2f}, F1 {f1:.2f}")


if __name__ == "__main__":
    run()
