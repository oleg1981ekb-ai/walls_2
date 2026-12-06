"""Этап 2. Автосверка по размерным цепочкам.
Размерные числа в этом PDF нарисованы контурами, а не текстом, поэтому число мы не читаем из слоя текста.
Вместо этого используем саму геометрию размера: засечки (45 градусов) на размерной линии и выносные линии.
Для каждого размера (пара соседних засечек) проверяем, есть ли у выносной линии грань стены из модели.
Если нет: либо в модели не хватает стены, либо выносная линия идёт к оси или колонне (это тоже показываем).
Необязательно (use_ocr): прочитать число через tesseract и сверить с расстоянием между засечками.
Результат: out/dimcheck.json."""
import itertools

import pdfplumber

from walls_2.common import cfg, jload, journal, jsave, mm_per_pt, pdf_path
from walls_2.s1_walls import raw_segments


def faces(walls, k):
    fv, fh = [], []
    for w in walls:
        if w.get("kind") == "vent":
            continue
        half = w["mm"] / k / 2
        (fv if w["orient"] == "v" else fh).append((w["c"] - half, w["c"] + half, w["a"], w["b"]))
    return fv, fh


def wall_at(fs, pos, along, tol_pos, tol_along):
    """Есть ли грань стены в позиции pos (допуск tol_pos) около точки вдоль стены along."""
    return any((abs(lo - pos) <= tol_pos or abs(hi - pos) <= tol_pos) and a - tol_along <= along <= b + tol_along
               for lo, hi, a, b in fs)


def collect(page, tick_len):
    segs = raw_segments(page)
    tmin, tmax = tick_len
    ticks, hl, vl = [], [], []
    for x0, y0, x1, y1 in segs:
        dx, dy = x1 - x0, y1 - y0
        L = (dx * dx + dy * dy) ** .5
        if tmin <= L <= tmax and abs(abs(dx) - abs(dy)) < 0.35 * max(abs(dx), abs(dy)):
            ticks.append(((x0 + x1) / 2, (y0 + y1) / 2))
        elif abs(dy) < 0.3 and abs(dx) > 20:
            hl.append((y0, min(x0, x1), max(x0, x1)))
        elif abs(dx) < 0.3 and abs(dy) > 8:
            vl.append((x0, min(y0, y1), max(y0, y1)))
    return ticks, hl, vl


def far_end(vl_or_hl, pos_along, line_pos, tol=3.2):
    """Выносная линия: ближайший перпендикулярный отрезок через размерную линию рядом с засечкой
    (центр засечки смещён от линии на 1-3 pt). Возвращает её конец, дальний от размерной линии."""
    cand = [(abs(p - pos_along), p, a, b) for p, a, b in vl_or_hl
            if abs(p - pos_along) <= tol and a - 1 <= line_pos <= b + 1 and (b - a) >= 4]
    if not cand:
        return None
    best = None
    best_dx = min(c_[0] for c_ in cand)
    for dx, p, a, b in cand:
        if dx - best_dx > 0.6:
            continue                       # берём линию(и), ближайшие к засечке
        end = a if abs(a - line_pos) > abs(b - line_pos) else b
        if best is None or abs(end - line_pos) > abs(best - line_pos):
            best = end
    return best


def ocr_number(png, box, vertical):
    try:
        import pytesseract
        from PIL import Image, ImageOps
    except ImportError:
        return None
    im = Image.open(png).crop(box).convert("L")
    if vertical:
        im = im.rotate(-90, expand=True)
    im = ImageOps.autocontrast(im).resize((im.width * 2, im.height * 2))
    t = pytesseract.image_to_string(im, config="--psm 7 -c tessedit_char_whitelist=0123456789").strip()
    return int(t) if t.isdigit() else None


def run(use_ocr=False, png=None):
    c = cfg()
    d = c["dimcheck"]
    k = mm_per_pt(c)
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    ticks, hl, vl = collect(page, d["tick_len_pt"])
    fv, fh = faces(jload("walls_v0.json"), k)
    tol = d["face_tolerance_pt"]
    res = []

    def chain(lines, horizontal):
        # lines: (позиция, от, до) размерных линий; засечки вдоль линии
        for pos, a, b in lines:
            on = sorted((t[0] if horizontal else t[1]) for t in ticks
                        if abs((t[1] if horizontal else t[0]) - pos) <= 3.5
                        and a - 2 <= (t[0] if horizontal else t[1]) <= b + 2)
            for t1, t2 in itertools.pairwise(on):
                span_mm = (t2 - t1) * k
                if span_mm < 250:
                    continue
                ends, _notes = [], []
                for t in (t1, t2):
                    fe = far_end(vl if horizontal else hl, t, pos)    # выносная линия через эту засечку
                    if fe is None:
                        ends.append(None)
                        continue
                    # конец выносной линии должен упираться в грань стены
                    ok = (wall_at(fv, t, fe, tol, d.get("along_tol_pt", 8)) if horizontal else wall_at(fh, t, fe, tol, d.get("along_tol_pt", 8)))
                    ends.append(ok)
                inside = (x0 - 30 <= (t1 if horizontal else pos) <= x1 + 30) and (y0 - 60 <= (pos if horizontal else t1) <= y1 + 60)
                if not inside:
                    continue
                item = {"orient": "h" if horizontal else "v", "line": round(pos, 1), "t": [round(t1, 1), round(t2, 1)],
                            "span_mm": round(span_mm), "ends": ends}
                if any(e is None for e in ends):
                    item.update(status="не связан", why="выносная линия у засечки не найдена")
                elif all(ends):
                    item.update(status="подтверждён", why="у обеих выносных линий есть грань стены")
                else:
                    item.update(status="стена не найдена", why="у одного из концов нет грани стены (пропуск в модели, ось или колонна)")
                res.append(item)

    chain(hl, True)
    chain(vl, False)
    if use_ocr and png:
        s = 260 / 72
        for r in res:
            m = (r["t"][0] + r["t"][1]) / 2
            if r["orient"] == "h":
                box = tuple(int(v * s) for v in (m - 18, r["line"] - 11, m + 18, r["line"] - 0.5))
            else:
                box = tuple(int(v * s) for v in (r["line"] - 11, m - 18, r["line"] - 0.5, m + 18))
            r["ocr"] = ocr_number(png, box, r["orient"] == "v")
            r["ocr_match"] = None if r["ocr"] is None else abs(r["ocr"] - r["span_mm"]) <= d["tolerance_mm"]
    jsave("dimcheck.json", res)
    cnt = {}
    for r in res:
        cnt[r["status"]] = cnt.get(r["status"], 0) + 1
    journal("dimcheck", total=len(res), **cnt, is_decision=False)
    print(f"Этап 2: размеров в области плана {len(res)}")
    for s_, v in sorted(cnt.items(), key=lambda t: -t[1]):
        print(f"  {s_}: {v} ({v / max(1, len(res)):.0%})")
    if use_ocr:
        read = [r for r in res if r.get("ocr") is not None]
        print(f"  OCR: прочитано {len(read)}, совпало с расстоянием {sum(1 for r in read if r['ocr_match'])}")


if __name__ == "__main__":
    import sys
    if "--ocr" in sys.argv:
        from walls_2 import review
        png, _ = review.render_page(260)      # лист картинкой 260 dpi: масштаб вырезок для OCR рассчитан на него
        run(use_ocr=True, png=png)
    else:
        run()
