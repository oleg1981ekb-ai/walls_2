# Код для реализации плана подсчёта помещений

Лист 29-05/23-АР.2 (кладочный план 2-го этажа, Литер 2, корпус 1). Источник один: векторный PDF, исходного DWG нет.

Каждый этап плана реализован отдельным файлом. Весь код ниже **запускался на этом листе от этапа 1 до этапа 11**, результаты прогона приведены в таблице. Это рабочий каркас, а не готовый инструмент: на этом листе он даёт результат хуже вашего проверенного эталона (см. раздел «Что показал прогон»).

## Как пользоваться

1. Создайте папку проекта и сохраните в неё каждый файл из этого документа под тем именем, которое указано в заголовке раздела.
2. Установите зависимости: `pip install pdfplumber pyyaml opencv-python numpy pillow openpyxl` (для OCR дополнительно `pytesseract` и программа `tesseract`). Нужна утилита `pdftoppm` из пакета poppler.
3. В `project.yaml` укажите путь к PDF (`sheet.pdf`) и к эталону (`etalon`). Папку проекта можно задать переменной `ROOMS_PROJECT`.
4. Запускайте этапы по номерам:
python run_all.py 1-3 # модель стен, сверка размеров, флаги
python run_all.py 4 --freeze # применить решения и зафиксировать стены v1.0
python run_all.py 6-8 # проёмы, контуры, типы, страницы проверки по типам
python run_all.py 9-11 # решения по помещениям, Excel и план, сверка с эталоном

text

Все результаты складываются в папку `out/`. Журнал решений пишется в `out/journal.jsonl` и не стирается.

## Что делает человек

| Этап | Вы делаете |
|---|---|
| 4 | открываете `out/walls_review.html`, отмечаете решения по каждой карточке, скачиваете файл и кладёте в папку проекта под именем `walls_review_decisions.json`; ручные правки стен пишете в `wall_decisions.yaml` |
| 5 | запускаете `python run_all.py 4 --freeze`: фиксация откажет, пока остались флаги высокого приоритета без решения |
| 8б | открываете страницы `out/types_<тип>.html`, отмечаете «верно» или исключения, скачиваете решения в папку проекта |
| 9 | ручные правки помещений (тип, объединение, исключение) пишете в `rooms_decisions.yaml` |

## Что показал прогон на этом листе

| Этап | Результат прогона | Оценка |
|---|---|---|
| 1. Модель стен | 1271 стена (толщины: 100 мм 271, 120 мм 227, 180 мм 199, 200 мм 307, 360 мм вентблок 174, 400 мм 93) | работает |
| 2. Сверка по размерам | 202 размера в области плана: 59 % не связаны с выносными линиями, 16 % подтверждены, 25 % «стена не найдена» (допуски 2,5 pt и 25 pt) | **слабо**, см. ниже |
| 3. Флаги | 563 флага: 33 «размер без стены», 34 «зазор в стыке», 496 «короткий обрывок»; в карточки идут 67 флагов первых двух типов | работает |
| 4-5. Решения и фиксация v1.0 | в прогоне решений не было, фиксация выполнена с ключом `--force` только для проверки цепочки | механика работает, человек не участвовал |
| 6. Проёмы | 66 отметок, 211 разрывов: 51 подтверждён по ведомости, 35 ширина не совпала с маркой, 56 дверь без отметки, 69 широкий разрыв без отметки | работает, 35 несовпадений нужно разобрать |
| 7. Контуры | 77 областей, 2 из них обломки-полосы | работает |
| 8а. Типы | номера 27, санузлы 18, прихожие 13, лестница 1, не определён 16; низкая уверенность у 70 из 77; коридор как тип не определён | **слабо** |
| 9-10. Выдача | Excel (формулы пересчитаны без ошибок) и план с номерами по центрам помещений; итого 75 помещений, ни одно не подтверждено человеком | механика работает; цифру 75 использовать нельзя |
| 11. Сверка с эталоном (82 помещения, без вентблоков 60) | верно 38, слито 22, пропущено 0, лишних областей 25; точность 0,51, полнота 0,63, F1 0,57 | оценка завышена: параметры подбирались на этом же листе |

### Главные оговорки

- **Этап 2 не закрывает значительную часть проверки, как предполагалось в плане.** Размерные числа в этом PDF нарисованы контурами, а не текстом, поэтому прочитать их из слоя текста нельзя. Вместо этого код измеряет расстояние между засечками и проверяет, есть ли у выносной линии грань стены из модели. Выносные линии находятся не всегда, а подтверждение «у обеих засечек есть стена» получилось лишь у 16 % размеров. Чтение чисел через OCR реализовано (`python s2_dimcheck.py --ocr`) и проверено: из 202 размеров прочитано 46, с расстоянием между засечками совпали только 2, то есть на этом шрифте (ISOCPEUR, курсив) OCR как есть не годится и по умолчанию выключен. Поэтому этап 2 стоит считать подсказкой, а не доказательством, и на этапе 4 нужна обзорная проверка стен человеком.
- **Типы помещений определяются слабо** (70 из 77 с низкой уверенностью), коридор не опознан. Этап 8б (проверка по типам человеком) обязателен.
- **Этап 6 различает открытые проходы и двери только по отметкам** (цифра в кружке), а они стоят не у каждой двери.
- **Эталон (82 помещения) не обновлён**: помещение в западном торце (ширина 3490 мм), найденное при разборе, в нём пока отсутствует, решение за вами.
- Прогон не подтверждает, что результат верен для другого листа: параметры подбирались на этом.

## Файлы

### project.yaml

```yaml
sheet:
  name: 29-05/23-АР.2
  title: Кладочный план 2-го этажа в осях 33-31, Литер 2, корпус 1
  pdf: /mnt/user-data/uploads/2026-11-29_ДОК_page004.pdf
  mm_per_pt: 35.2
  plan_area_pt:
  - 535
  - 240
  - 2145
  - 730
  page_width_pt: 2526
walls:
  standard_thickness_mm:
  - 100
  - 120
  - 180
  - 200
  - 400
  tolerance_pt: 0.6
  min_len_pt: 8
  min_overlap_pt: 8
  column_pair_400_overlap_factor: 1.5
openings:
  gap_min_mm: 600
  gap_max_mm: 4000
  schedule_mm:
    1: 1000
    2: 910
    3: 810
    4: 1450
    5: 1300
    6: 1350
    7: 2400
    8: 1600
    9: 2400
  mark_radius_pt: 40
  standard_door_max_mm: 1050
counting_rules:
  count_door_bounded_rooms: true
  count_balconies: false
  lift_hall_includes_shafts: true
  sections:
  - Номера
  - Санузлы и прихожие
  - Коридоры
  - Лестничное ядро
  - Шахты и вентканалы
  - Балконы
merges:
- - Прихожая С1
  - Отсек С2
- - Прихожая С8
  - Прихожая С9
- - Прихожая С10
  - Прихожая С11
- - Прихожая С12
  - Прихожая С13
- - Прихожая Ю1
  - Прихожая Ю2
- - Прихожая С2
  - Прихожая С3
etalon: /mnt/user-data/outputs/project/etalon_82.json
contours:
  extra_thickness_mm:
  - 360
  frame_around_plan: true
  min_region_area_pt2: 150
  dilate_px: 5
dimcheck:
  tolerance_mm: 25
  face_tolerance_pt: 2.5
  tick_len_pt:
  - 2
  - 10
  along_tol_pt: 25
flags:
  junction_gap_max_mm: 200
  short_wall_max_mm: 700
  crop_half_pt: 45
common.py
python
"""Общие функции проекта. Папка проекта задаётся переменной ROOMS_PROJECT (по умолчанию рядом со скриптами)."""
import datetime
import json
import os
import pathlib

import yaml

ROOT = pathlib.Path(os.environ.get("ROOMS_PROJECT", pathlib.Path(__file__).resolve().parent))
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)


def cfg():
    return yaml.safe_load(open(ROOT / "project.yaml", encoding="utf-8"))


def pdf_path(c=None):
    c = c or cfg()
    p = pathlib.Path(c["sheet"]["pdf"])
    return p if p.is_absolute() else ROOT / p


def jload(name):
    return json.load(open(OUT / name, encoding="utf-8"))


def jsave(name, obj):
    json.dump(obj, open(OUT / name, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def journal(event, **kw):
    """Журнал решений: каждая правка модели записывается сюда и не стирается."""
    rec = dict(ts=datetime.datetime.now().isoformat(timespec="seconds"), event=event, **kw)
    with open(OUT / "journal.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def mm_per_pt(c=None):
    return (c or cfg())["sheet"]["mm_per_pt"]
s1_walls.py (этап 1)
python
"""Этап 1. Модель стен v0: пары параллельных линий стандартной толщины (ADR-002).
Результат: out/walls_v0.json и out/walls_v0.svg."""
from collections import defaultdict

import pdfplumber

from common import OUT, cfg, jsave, journal, mm_per_pt, pdf_path


def raw_segments(page):
    """Все отрезки листа: линии, рёбра прямоугольников, звенья незаполненных ломаных."""
    segs = [(l["x0"], l["top"], l["x1"], l["bottom"]) for l in page.lines]
    for r in page.rects:
        x0, y0, x1, y1 = r["x0"], r["top"], r["x1"], r["bottom"]
        segs += [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]
    for c in page.curves:
        if c.get("fill"):
            continue  # заливка: стрелки, точки, штриховка
        pts = c.get("pts") or []
        segs += [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:])]
    return segs


def split_orient(segs, min_len):
    v, h = [], []
    for x0, y0, x1, y1 in segs:
        if abs(x0 - x1) < 0.4 and abs(y1 - y0) >= min_len:
            v.append((round(x0, 2),) + tuple(sorted((y0, y1))))
        elif abs(y0 - y1) < 0.4 and abs(x1 - x0) >= min_len:
            h.append((round(y0, 2),) + tuple(sorted((x0, x1))))
    return sorted(set(v)), sorted(set(h))


def find_pairs(lines, w, kinds):
    """lines: (позиция, от, до). Пара = две линии на стандартном расстоянии с перекрытием.
    kinds: {толщина_мм: тип}, тип 'wall' или 'vent'. Возвращает (центр, мм, от, до, тип)."""
    k = 1.0 / mm_per_pt()
    tol, min_ov = w["tolerance_pt"], w["min_overlap_pt"]
    max_d = max(kinds) * k + tol
    out = []
    for i, a in enumerate(lines):
        for b in lines[i + 1:]:
            d = b[0] - a[0]
            if d > max_d:
                break
            ov0, ov1 = max(a[1], b[1]), min(a[2], b[2])
            for mm, kind in kinds.items():
                need = min_ov
                if mm == 400:  # колонна 400x400 или выносные линии: стена только если длиннее колонны
                    need = max(min_ov, w["column_pair_400_overlap_factor"] * mm * k)
                if abs(d - mm * k) < tol and ov1 - ov0 >= need:
                    out.append(((a[0] + b[0]) / 2, mm, ov0, ov1, kind))
    return out


def merge_pairs(pairs, pos_tol=1.5):
    """Склеиваем куски одной стены (близкий центр и толщина) в сплошные интервалы."""
    groups = defaultdict(list)
    for c, mm, a, b, kind in pairs:
        groups[(round(c / pos_tol), mm, kind)].append((c, a, b))
    segs = []
    for (_, mm, kind), items in groups.items():
        items.sort(key=lambda t: t[1])
        c = sum(t[0] for t in items) / len(items)
        cur = [items[0][1], items[0][2]]
        for _, a, b in items[1:]:
            if a <= cur[1] + 1.0:
                cur[1] = max(cur[1], b)
            else:
                segs.append((c, mm, cur[0], cur[1], kind))
                cur = [a, b]
        segs.append((c, mm, cur[0], cur[1], kind))
    return segs


def build_walls():
    c = cfg()
    w = c["walls"]
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    page = pdfplumber.open(pdf_path(c)).pages[0]
    v, h = split_orient(raw_segments(page), w["min_len_pt"])
    v = [l for l in v if x0 <= l[0] <= x1]
    h = [l for l in h if y0 <= l[0] <= y1]
    kinds = {mm: "wall" for mm in w["standard_thickness_mm"]}
    for mm in c["contours"]["extra_thickness_mm"]:
        kinds[mm] = "vent"          # вентблок: нужен для контуров, не для проверки стен
    walls = []
    for orient, lines in (("v", v), ("h", h)):
        for n, (cc, mm, a, b, kind) in enumerate(merge_pairs(find_pairs(lines, w, kinds))):
            walls.append(dict(id=f"{orient.upper()}{n:04d}", orient=orient, c=round(cc, 2), mm=mm,
                              a=round(a, 2), b=round(b, 2), kind=kind, src="auto"))
    return walls


def write_svg(walls, name="walls_v0.svg", bg_png=None):
    c = cfg()
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    k = mm_per_pt(c)
    col = {100: "#1f77b4", 120: "#17becf", 180: "#2ca02c", 200: "#d62728", 400: "#9467bd", 360: "#ff7f0e"}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {x1 - x0} {y1 - y0}">']
    if bg_png:
        parts.append(f'<image href="{bg_png}" x="0" y="0" width="{c["sheet"].get("page_width_pt", 2526)}" opacity="0.35"/>')
    for wl in walls:
        half = wl["mm"] / k / 2
        if wl["orient"] == "v":
            r = (wl["c"] - half, wl["a"], 2 * half, wl["b"] - wl["a"])
        else:
            r = (wl["a"], wl["c"] - half, wl["b"] - wl["a"], 2 * half)
        parts.append(f'<rect x="{r[0]:.2f}" y="{r[1]:.2f}" width="{r[2]:.2f}" height="{r[3]:.2f}" '
                     f'fill="{col.get(wl["mm"], "#444")}" fill-opacity="0.55"><title>{wl["id"]} {wl["mm"]} мм</title></rect>')
    parts.append("</svg>")
    (OUT / name).write_text("\n".join(parts), encoding="utf-8")


def run():
    walls = build_walls()
    jsave("walls_v0.json", walls)
    write_svg(walls)
    n = {k: sum(1 for w in walls if w["mm"] == k) for k in sorted({w["mm"] for w in walls})}
    journal("walls_v0_built", count=len(walls), by_thickness=n)
    print(f"Этап 1: стен {len(walls)}, по толщине (мм): {n}")


if __name__ == "__main__":
    run()
s2_dimcheck.py (этап 2)
python
"""Этап 2. Автосверка по размерным цепочкам.
Размерные числа в этом PDF нарисованы контурами, а не текстом, поэтому число мы не читаем из слоя текста.
Вместо этого используем саму геометрию размера: засечки (45 градусов) на размерной линии и выносные линии.
Для каждого размера (пара соседних засечек) проверяем, есть ли у выносной линии грань стены из модели.
Если нет: либо в модели не хватает стены, либо выносная линия идёт к оси или колонне (это тоже показываем).
Необязательно (use_ocr): прочитать число через tesseract и сверить с расстоянием между засечками.
Результат: out/dimcheck.json."""
import pdfplumber

from common import OUT, cfg, jload, jsave, journal, mm_per_pt, pdf_path
from s1_walls import raw_segments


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
            for t1, t2 in zip(on, on[1:]):
                span_mm = (t2 - t1) * k
                if span_mm < 250:
                    continue
                ends, notes = [], []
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
                item = dict(orient="h" if horizontal else "v", line=round(pos, 1), t=[round(t1, 1), round(t2, 1)],
                            span_mm=round(span_mm), ends=ends)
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
    journal("dimcheck", total=len(res), **cnt)
    print(f"Этап 2: размеров в области плана {len(res)}")
    for s_, v in sorted(cnt.items(), key=lambda t: -t[1]):
        print(f"  {s_}: {v} ({v / max(1, len(res)):.0%})")
    if use_ocr:
        read = [r for r in res if r.get("ocr") is not None]
        print(f"  OCR: прочитано {len(read)}, совпало с расстоянием {sum(1 for r in read if r['ocr_match'])}")


if __name__ == "__main__":
    import sys
    if "--ocr" in sys.argv:
        import review
        png, _ = review.render_page(260)      # лист картинкой 260 dpi: масштаб вырезок для OCR рассчитан на него
        run(use_ocr=True, png=png)
    else:
        run()
review.py (страницы проверки для этапов 3, 4, 8б)
python
"""Проверка человеком: вырезки из плана и страница с карточками (один HTML-файл).
Страница сохраняет выбор в браузере и выгружает решения в файл. Пользователь только нажимает кнопки."""
import html
import json
import subprocess

from PIL import Image, ImageDraw

from common import OUT, cfg, pdf_path


def render_page(dpi=200):
    """Рисуем лист картинкой один раз, дальше режем вырезки из неё."""
    base = OUT / "page"
    subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-singlefile", str(pdf_path()), str(base)], check=True)
    return OUT / "page.png", dpi / 72


def crop(png, scale, x, y, half, out, outline=None):
    """Вырезка вокруг точки (x, y) в pt. outline: список точек контура в pt, рисуется красным."""
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(png).convert("RGB")
    box = tuple(int(v * scale) for v in (x - half, y - half, x + half, y + half))
    c = im.crop(box)
    d = ImageDraw.Draw(c)
    cx, cy = c.width // 2, c.height // 2
    d.line((cx - 14, cy, cx + 14, cy), fill=(255, 0, 0), width=3)
    d.line((cx, cy - 14, cx, cy + 14), fill=(255, 0, 0), width=3)
    if outline:
        pts = [((px - x + half) * scale, (py - y + half) * scale) for px, py in outline]
        d.line(pts + [pts[0]], fill=(255, 0, 0), width=3)
    c.save(OUT / out)


PAGE = """<!doctype html><html lang="ru"><meta charset="utf-8"><title>{title}</title>
<style>body{{font:15px system-ui;max-width:1100px;margin:24px auto;padding:0 12px}}
.card{{border:1px solid #bbb;border-radius:8px;margin:12px 0;padding:10px;display:flex;gap:14px}}
.card img{{max-width:420px;border:1px solid #ddd}} .done{{background:#eef8ee}}
.bar{{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #ccc}}
label{{display:block;margin:4px 0}} button{{padding:6px 12px}}</style>
<div class="bar"><b>{title}</b> · решено <span id="n">0</span> из {total}
<button onclick="dl()">Скачать решения</button></div><div id="c"></div>
<script>
const items={items};const acts={acts};const key="rooms-{slug}";
let st=JSON.parse(localStorage.getItem(key)||"{{}}");
function render(){{document.getElementById("c").innerHTML=items.map(it=>`<div class="card ${{st[it.id]?"done":""}}">
<img src="${{it.img}}"><div><b>${{it.id}}</b> ${{it.title}}<p>${{it.text}}</p>
${{acts.map(a=>`<label><input type="radio" name="${{it.id}}" ${{st[it.id]==a?"checked":""}} onchange="pick('${{it.id}}','${{a}}')"> ${{a}}</label>`).join("")}}</div></div>`).join("");
document.getElementById("n").textContent=Object.keys(st).length;}}
function pick(i,a){{st[i]=a;localStorage.setItem(key,JSON.stringify(st));render();}}
function dl(){{const b=new Blob([JSON.stringify(st,null,1)],{{type:"application/json"}});
const a=document.createElement("a");a.href=URL.createObjectURL(b);a.download="{slug}_decisions.json";a.click();}}
render();</script></html>"""


def build_page(slug, title, items, actions):
    """items: [{id, title, text, img}]. Создаёт out/<slug>.html"""
    esc = [{k: html.escape(str(v)) for k, v in it.items()} for it in items]
    (OUT / f"{slug}.html").write_text(PAGE.format(
        title=html.escape(title), total=len(items), items=json.dumps(esc, ensure_ascii=False),
        acts=json.dumps(actions, ensure_ascii=False), slug=slug), encoding="utf-8")
s3_flags.py (этап 3)
python
"""Этап 3. Флаги подозрительных мест + карточки для проверки (этап 4).
Флаги: несошедшиеся размеры, засечки без стены, зазоры в стыках стен, короткие обрывки стен.
Результат: out/flags.json и out/walls_review.html."""
from common import cfg, jload, jsave, journal, mm_per_pt
import review

PRIORITY = {"dim_no_wall": 1, "junction_gap": 2, "short_wall": 3}


def run(make_cards=True, limit=150, include_short=False):
    c = cfg()
    k = mm_per_pt(c)
    fl = c["flags"]
    walls = [w for w in jload("walls_v0.json") if w["kind"] == "wall"]
    flags = []
    # 1) засечки размеров, у которых нет стены в модели
    for r in jload("dimcheck.json"):
        if r["status"] == "стена не найдена":
            i = 0 if r["ends"][0] is False else 1
            x, y = (r["t"][i], r["line"]) if r["orient"] == "h" else (r["line"], r["t"][i])
            flags.append(dict(type="dim_no_wall", x=x, y=y, text=f"Размер {r['span_mm']} мм: у засечки нет стены в модели"))
    # 2) зазоры между концами стен на одной оси (неплотные стыки)
    by_axis = {}
    for w in walls:
        by_axis.setdefault((w["orient"], round(w["c"] / 2.0)), []).append(w)
    for (o, _), items in by_axis.items():
        items.sort(key=lambda w: w["a"])
        for p, q in zip(items, items[1:]):
            gap = (q["a"] - p["b"]) * k
            if 0 < gap <= fl["junction_gap_max_mm"]:
                mid = (p["b"] + q["a"]) / 2
                x, y = (p["c"], mid) if o == "v" else (mid, p["c"])
                flags.append(dict(type="junction_gap", x=x, y=y, text=f"Зазор {gap:.0f} мм между концами стен"))
    # 3) короткие обрывки: возможно, не стена
    for w in walls:
        if (w["b"] - w["a"]) * k < fl["short_wall_max_mm"] and w["mm"] != 400:
            mid = (w["a"] + w["b"]) / 2
            x, y = (w["c"], mid) if w["orient"] == "v" else (mid, w["c"])
            flags.append(dict(type="short_wall", x=x, y=y, text=f"Короткий участок {(w['b'] - w['a']) * k:.0f} мм, толщина {w['mm']} мм"))
    for n, f in enumerate(sorted(flags, key=lambda f: PRIORITY[f["type"]]), 1):
        f["id"] = f"F{n:04d}"
        f["priority"] = PRIORITY[f["type"]]
        f["x"], f["y"] = round(f["x"], 1), round(f["y"], 1)
    flags = sorted(flags, key=lambda f: f["id"])
    jsave("flags.json", flags)
    cnt = {}
    for f in flags:
        cnt[f["type"]] = cnt.get(f["type"], 0) + 1
    journal("flags_built", total=len(flags), **cnt)
    print(f"Этап 3: флагов {len(flags)}: {cnt}")
    if make_cards:
        png, sc = review.render_page(200)
        items = []
        shown = [f for f in flags if include_short or f["priority"] <= 2][:limit]
        for f in shown:
            review.crop(png, sc, f["x"], f["y"], fl["crop_half_pt"], f"crop_{f['id']}.png")
            items.append(dict(id=f["id"], title=f["type"], text=f["text"], img=f"crop_{f['id']}.png"))
        review.build_page("walls_review", "Проверка стен: подозрительные места", items,
                          ["стена верна", "это не стена", "нужно добавить стену", "изменить толщину"])
        print(f"  карточек: {len(items)} из {len(flags)} (out/walls_review.html); короткие обрывки в карточки не входят")


if __name__ == "__main__":
    import sys
    run(include_short="--all" in sys.argv)
s4_apply.py (этапы 4 и 5)
python
"""Этап 4-5. Применение решений по стенам и фиксация модели v1.0.
Решения берутся из файла walls_review_decisions.json (его скачивает страница проверки) и из wall_decisions.yaml
(ручные правки: добавить стену, изменить толщину). Все правки пишутся в журнал.
Фиксация v1.0 запрещена, пока есть флаги высокого приоритета без решения (флаг --force отменяет запрет)."""
import json
import sys

import yaml

from common import OUT, ROOT, jload, jsave, journal
from s1_walls import write_svg


def run(freeze=False, force=False):
    walls = {w["id"]: w for w in jload("walls_v0.json")}
    flags = {f["id"]: f for f in jload("flags.json")}
    dec_path = ROOT / "walls_review_decisions.json"
    decisions = json.load(open(dec_path, encoding="utf-8")) if dec_path.exists() else {}
    manual_path = ROOT / "wall_decisions.yaml"
    manual = yaml.safe_load(open(manual_path, encoding="utf-8")) if manual_path.exists() else {}
    manual = manual or {}
    # ручные правки: remove: [id], thickness: {id: мм}, add: [{orient, c, mm, a, b}]
    for wid in manual.get("remove", []):
        if walls.pop(wid, None):
            journal("wall_removed", wall=wid)
    for wid, mm in (manual.get("thickness") or {}).items():
        if wid in walls:
            walls[wid]["mm"] = mm
            journal("wall_thickness", wall=wid, mm=mm)
    for n, w in enumerate(manual.get("add", []), 1):
        wid = f"M{n:04d}"
        walls[wid] = dict(id=wid, kind="wall", src="manual", **w)
        journal("wall_added", wall=wid, **w)
    for fid, act in decisions.items():
        journal("flag_decision", flag=fid, action=act)
    open_flags = [f["id"] for f in flags.values() if f["priority"] <= 2 and f["id"] not in decisions]
    out = list(walls.values())
    jsave("walls_current.json", out)
    write_svg(out, "walls_current.svg")
    print(f"Этап 4: стен {len(out)}, решений по флагам {len(decisions)}, открытых флагов высокого приоритета {len(open_flags)}")
    if freeze:
        if open_flags and not force:
            print("Фиксация v1.0 отклонена: есть флаги без решения. Закройте их или запустите с --force.")
            return False
        jsave("walls_v1.0.json", out)
        write_svg(out, "walls_v1.0.svg")
        journal("walls_frozen", version="1.0", count=len(out), forced=bool(open_flags))
        print("Модель стен v1.0 зафиксирована: out/walls_v1.0.json")
    return True


if __name__ == "__main__":
    run(freeze="--freeze" in sys.argv, force="--force" in sys.argv)
s6_openings.py (этап 6)
python
"""Этап 6. Проёмы: разрывы между концами стен на одной оси + отметки (цифра в кружке) + ведомость проёмов.
Для каждого разрыва ищем ближайшую отметку, сверяем ширину с маркой по ведомости (project.yaml: openings.schedule_mm).
Результат: out/openings.json со статусом каждого проёма."""
import re
from collections import defaultdict

import pdfplumber

from common import cfg, jload, jsave, journal, mm_per_pt, pdf_path


def marks(page, area):
    x0, y0, x1, y1 = area
    out = []
    circles = [cv for cv in page.curves if 9 <= cv["x1"] - cv["x0"] <= 16 and 9 <= cv["bottom"] - cv["top"] <= 16]
    for w in page.extract_words():
        if re.fullmatch(r"[1-9]", w["text"]) and x0 <= w["x0"] <= x1 and y0 <= w["top"] <= y1:
            cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
            if any(abs((cv["x0"] + cv["x1"]) / 2 - cx) < 3 and abs((cv["top"] + cv["bottom"]) / 2 - cy) < 3 for cv in circles):
                out.append(dict(x=cx, y=cy, mark=int(w["text"])))
    return out


def run(walls_file="walls_v1.0.json"):
    c = cfg()
    o = c["openings"]
    k = mm_per_pt(c)
    page = pdfplumber.open(pdf_path(c)).pages[0]
    mk = marks(page, c["sheet"]["plan_area_pt"])
    sched = {int(m): w for m, w in o["schedule_mm"].items()}
    walls = [w for w in jload(walls_file) if w["kind"] == "wall"]
    by_axis = defaultdict(list)
    for w in walls:
        by_axis[(w["orient"], round(w["c"] / 2.0))].append(w)
    res = []
    for (orient, _), items in by_axis.items():
        items.sort(key=lambda w: w["a"])
        for p, q in zip(items, items[1:]):
            gap = (q["a"] - p["b"]) * k
            if not (o["gap_min_mm"] <= gap <= o["gap_max_mm"]):
                continue
            mid = (p["b"] + q["a"]) / 2
            x, y = (p["c"], mid) if orient == "v" else (mid, p["c"])
            near = sorted(((m["x"] - x) ** 2 + (m["y"] - y) ** 2, m) for m in mk)
            m = near[0][1] if near and near[0][0] <= o["mark_radius_pt"] ** 2 else None
            item = dict(orient=orient, x=round(x, 1), y=round(y, 1), gap_mm=round(gap))
            if m:
                width = sched.get(m["mark"])
                item["mark"] = m["mark"]
                ok = width is not None and abs(gap - width) <= 60
                item["status"] = "подтверждён" if ok else "ширина не совпала с маркой"
            elif gap <= o["standard_door_max_mm"]:
                item["status"] = "дверь без отметки"
            else:
                item["status"] = "широкий разрыв без отметки"      # возможно, открытый проход, не дверь
            res.append(item)
    for n, r in enumerate(res, 1):
        r["id"] = f"O{n:04d}"
    jsave("openings.json", res)
    cnt = {}
    for r in res:
        cnt[r["status"]] = cnt.get(r["status"], 0) + 1
    journal("openings", total=len(res), marks=len(mk), **cnt)
    print(f"Этап 6: отметок {len(mk)}, проёмов-разрывов {len(res)}: {cnt}")


if __name__ == "__main__":
    import sys
    run(sys.argv[1] if len(sys.argv) > 1 else "walls_v1.0.json")
s7_contours.py (этап 7)
python
"""Этап 7. Контуры помещений: заливка свободных областей между стенами v1.0.
Проёмы закрываются по результатам этапа 6 (кроме широких разрывов без отметки: это открытые проходы).
Результат: out/rooms_contours.json и out/regions.npy (карта областей)."""
import cv2
import numpy as np

from common import OUT, cfg, jload, jsave, journal, mm_per_pt

K = 2  # пикселей на pt


def run(walls_file="walls_v1.0.json"):
    c = cfg()
    k = mm_per_pt(c)
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    walls = jload(walls_file)
    w_px, h_px = int((x1 - x0) * K), int((y1 - y0) * K)
    mask = np.zeros((h_px, w_px), np.uint8)

    def px(x, y):
        return int(round((x - x0) * K)), int(round((y - y0) * K))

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
    n, lab, stats, cent = cv2.connectedComponentsWithStats((mask == 0).astype(np.uint8), connectivity=4)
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
        rooms.append(dict(
            id=f"R{len(rooms) + 1:03d}", region=int(i), area_m2=round(area * k * k / 1e6, 2),
            bbox=[round(xs_.min() / K + x0, 1), round(ys_.min() / K + y0, 1), round(xs_.max() / K + x0, 1), round(ys_.max() / K + y0, 1)],
            pole=[round(px_ / K + x0, 1), round(py_ / K + y0, 1)],
            polygon=[[round(a / K + x0, 1), round(b / K + y0, 1)] for a, b in poly],
            fragment=bool(min(bw, bh) < 8)))                            # узкая полоса: обломок, не помещение
    np.save(OUT / "regions.npy", lab)
    jsave("rooms_contours.json", rooms)
    frag = sum(1 for r in rooms if r["fragment"])
    journal("contours", rooms=len(rooms), fragments=frag, closed_openings=closed)
    print(f"Этап 7: областей {len(rooms)} (обломков-полос {frag}), закрыто проёмов {closed}")


if __name__ == "__main__":
    import sys
    run(sys.argv[1] if len(sys.argv) > 1 else "walls_v1.0.json")
s8_classify.py (этап 8а)
python
"""Этап 8а. Классификация помещений по типам с указанием основания и уверенности.
Правила (все пороги в коде видны и меняются): санузел = небольшая площадь + вентблок рядом + проём марки 3;
коридор = длинная узкая область; лестница = проём марки 4; номер = большая область с окном и т.д.
Результат: out/rooms_typed.json. Каждому помещению записывается тип, причины и уверенность."""
import numpy as np

from common import OUT, cfg, jload, jsave, journal, mm_per_pt

K = 2


def run():
    c = cfg()
    k = mm_per_pt(c)
    x0, y0, _, _ = c["sheet"]["plan_area_pt"]
    rooms = jload("rooms_contours.json")
    lab = np.load(OUT / "regions.npy")
    openings = jload("openings.json")
    vents = [w for w in jload("walls_v1.0.json") if w["kind"] == "vent"]

    def region_at(x, y):
        px, py = int(round((x - x0) * K)), int(round((y - y0) * K))
        return {int(lab[yy, xx]) for yy in range(max(0, py - 5), min(lab.shape[0], py + 6))
                for xx in range(max(0, px - 5), min(lab.shape[1], px + 6)) if lab[yy, xx] > 0}

    touch, vent_in = {}, {}
    for o in openings:                                   # какие области касается каждый проём
        for r in region_at(o["x"], o["y"]):
            touch.setdefault(r, []).append(o)
    for v in vents:
        mid = (v["a"] + v["b"]) / 2
        x, y = (v["c"], mid) if v["orient"] == "v" else (mid, v["c"])
        for r in region_at(x, y):
            vent_in[r] = vent_in.get(r, 0) + 1
    for r in rooms:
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
        elif 4 in marks and a >= 8:
            t, conf = "Лестница", "средняя"
        elif aspect >= 5 and a >= 25:
            t, conf = "Коридор", "средняя"
        elif a >= 12 and any(m in (7, 8, 9) for m in marks):
            t, conf = "Гостиничный номер", "средняя"
        elif a >= 12:
            t, conf = "Гостиничный номер", "низкая"
        elif a < 12 and len(ops) >= 2 and not nv:
            t, conf = "Прихожая", "низкая"
        r.update(type=t, why=why, confidence=conf)
    jsave("rooms_typed.json", rooms)
    cnt = {}
    for r in rooms:
        cnt[r["type"]] = cnt.get(r["type"], 0) + 1
    low = sum(1 for r in rooms if r["confidence"] == "низкая")
    journal("classified", **cnt)
    print(f"Этап 8а: {cnt}; низкая уверенность: {low}")
    # контрольная сверка счётчиков: санузлов должно быть столько же, сколько вентблоков с проёмом 3
    nb = cnt.get("Санузел", 0)
    marks3 = sum(1 for o in openings if o.get("mark") == 3)
    print(f"  сверка: санузлов {nb}, проёмов марки 3 {marks3}, вентблоков (kind=vent) {len(vents)}")


if __name__ == "__main__":
    run()
s8b_type_review.py (этап 8б)
python
"""Этап 8б. Проверка по типам: по одной странице на каждый тип помещений (мозаика карточек).
Человек подтверждает правило целиком, отмечая «верно» у каждого помещения, и отмечает исключения.
Результат: out/types_<тип>.html; решения скачиваются файлом types_<тип>_decisions.json."""
from common import cfg, jload, journal
import review


def run():
    rooms = [r for r in jload("rooms_typed.json") if r["type"] != "обломок"]
    png, sc = review.render_page(200)
    half = cfg()["flags"]["crop_half_pt"]
    types = sorted({r["type"] for r in rooms})
    for t in types:
        items = []
        for r in [r for r in rooms if r["type"] == t]:
            fn = f"room_{r['id']}.png"
            review.crop(png, sc, r["pole"][0], r["pole"][1], max(half, 40), fn, outline=r["polygon"])
            items.append(dict(id=r["id"], title=f"{t} (уверенность: {r['confidence']})",
                              text="; ".join(r["why"]), img=fn))
        slug = "types_" + t.replace(" ", "_")
        review.build_page(slug, f"Проверка типа: {t} ({len(items)})", items,
                          ["верно", "неверный тип", "объединить с соседним", "не считать"])
        print(f"  {t}: {len(items)} карточек -> out/{slug}.html")
    journal("type_review_built", types=types)


if __name__ == "__main__":
    run()
s9_apply.py (этап 9)
python
"""Этап 9. Применение решений по помещениям: тип, объединение, исключение.
Источники: types_*_decisions.json (скачивает страница 8б) и rooms_decisions.yaml (ручные правки):
  type: {R012: Санузел}   merge: [[R010, R011]]   exclude: [R020]
Результат: out/rooms_final.json. Помещения с невыбранным решением помечаются как неподтверждённые."""
import glob
import json

import yaml

from common import OUT, ROOT, jload, jsave, journal


def run():
    rooms = {r["id"]: r for r in jload("rooms_typed.json")}
    status = {}
    for f in glob.glob(str(ROOT / "types_*_decisions.json")):
        for rid, act in json.load(open(f, encoding="utf-8")).items():
            status[rid] = act
            journal("room_decision", room=rid, action=act)
    p = ROOT / "rooms_decisions.yaml"
    man = (yaml.safe_load(open(p, encoding="utf-8")) if p.exists() else None) or {}
    for rid, t in (man.get("type") or {}).items():
        if rid in rooms:
            rooms[rid]["type"], rooms[rid]["confidence"] = t, "подтверждено вручную"
            journal("room_type", room=rid, type=t)
    for a, b in man.get("merge") or []:
        if a in rooms and b in rooms:
            ra, rb = rooms[a], rooms.pop(b)
            ra["polygon"] += rb["polygon"]
            ra["area_m2"] = round(ra["area_m2"] + rb["area_m2"], 2)
            ra["merged_with"] = ra.get("merged_with", []) + [b]
            journal("room_merge", a=a, b=b)
    for rid in man.get("exclude") or []:
        if rooms.pop(rid, None):
            journal("room_excluded", room=rid)
    final = []
    for r in rooms.values():
        if r["type"] == "обломок" or status.get(r["id"]) == "не считать":
            continue
        r["verified"] = status.get(r["id"]) == "верно" or r["confidence"] == "подтверждено вручную"
        final.append(r)
    final.sort(key=lambda r: (round(r["pole"][1] / 70), r["pole"][0]))      # ряды сверху вниз, внутри ряда слева направо
    for n, r in enumerate(final, 1):
        r["no"] = n
    jsave("rooms_final.json", final)
    ver = sum(1 for r in final if r["verified"])
    print(f"Этап 9: помещений {len(final)}, подтверждено человеком {ver}, не подтверждено {len(final) - ver}")


if __name__ == "__main__":
    run()
s10_export.py (этап 10)
python
"""Этап 10. Выдача: Excel по разделам, план с номерами, экспликация.
Номера ставятся в самую просторную точку каждого помещения (pole), поэтому центрируются автоматически.
Результат: out/rooms_count.xlsx и out/plan_numbered.png."""
from collections import Counter

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image, ImageDraw, ImageFont

from common import OUT, cfg, jload, journal
import review

SECTIONS = [("Номера", ["Гостиничный номер"]), ("Санузлы и прихожие", ["Санузел", "Прихожая"]),
            ("Коридоры", ["Коридор"]), ("Лестничное ядро", ["Лестница", "Лифтовый холл"]),
            ("Шахты и вентканалы", ["Шахта", "Вентканал", "Техпомещение"]), ("Не определено", ["не определён"])]
COLORS = {"Гостиничный номер": (0, 90, 200), "Санузел": (210, 50, 0), "Прихожая": (0, 150, 60),
          "Коридор": (0, 150, 60), "Лестница": (120, 40, 160), "не определён": (90, 90, 90)}


def excel(rooms):
    wb = Workbook()
    sm = wb.active
    sm.title = "Итоги"
    hdr = ["№", "Тип", "Площадь, м2", "Уверенность", "Подтверждено", "Основание"]
    fnt, fill = Font(name="Arial", bold=True), PatternFill("solid", fgColor="D9E1F2")

    def sheet(title, items):
        ws = wb.create_sheet(title)
        ws.append(hdr)
        for cell in ws[1]:
            cell.font, cell.fill, cell.alignment = fnt, fill, Alignment(horizontal="center", wrap_text=True)
        for r in items:
            ws.append([r["no"], r["type"], r["area_m2"], r["confidence"], "да" if r["verified"] else "нет", "; ".join(r["why"])])
        for col, w in zip("ABCDEF", (6, 22, 12, 16, 14, 60)):
            ws.column_dimensions[col].width = w
        ws.freeze_panes = "A2"

    for title, types in SECTIONS:
        sheet(title, [r for r in rooms if r["type"] in types])
    sheet("Неподтверждённые", [r for r in rooms if not r["verified"]])
    sm.append(["Раздел", "Количество"])
    for cell in sm[1]:
        cell.font, cell.fill = fnt, fill
    for title, _ in SECTIONS:
        sm.append([title, f"=COUNTA('{title}'!A2:A1000)"])
    n = len(SECTIONS) + 1
    sm.append(["ВСЕГО", f"=SUM(B2:B{n})"])
    sm.append(["Из них не подтверждено человеком", "=COUNTA('Неподтверждённые'!A2:A1000)"])
    sm.column_dimensions["A"].width, sm.column_dimensions["B"].width = 36, 14
    wb.save(OUT / "rooms_count.xlsx")


def numbered_plan(rooms):
    png, sc = review.render_page(150)
    im = Image.open(png).convert("RGB")
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    for r in rooms:
        x, y = r["pole"][0] * sc, r["pole"][1] * sc
        col = COLORS.get(r["type"], (60, 60, 60))
        d.ellipse((x - 16, y - 16, x + 16, y + 16), fill=(255, 255, 255), outline=col, width=3)
        t = str(r["no"])
        d.text((x - d.textlength(t, font=f) / 2, y - 13), t, fill=col, font=f)
    x0, y0, x1, y1 = cfg()["sheet"]["plan_area_pt"]
    im.crop(tuple(int(v * sc) for v in (x0, y0, x1, y1))).save(OUT / "plan_numbered.png")


def run():
    rooms = jload("rooms_final.json")
    excel(rooms)
    numbered_plan(rooms)
    cnt = Counter(r["type"] for r in rooms)
    journal("exported", total=len(rooms), **cnt)
    print(f"Этап 10: помещений {len(rooms)}: {dict(cnt)}; out/rooms_count.xlsx, out/plan_numbered.png")


if __name__ == "__main__":
    run()
s11_validate.py (этап 11)
python
"""Этап 11. Проверка по эталону: точность, полнота, F1. Для нового листа укажите свой etalon в project.yaml.
Помещение эталона считается найденным, если его точка лежит в области, где нет других помещений эталона."""
import json
from collections import defaultdict

import numpy as np

from common import OUT, cfg, jload, journal

K = 2


def run():
    c = cfg()
    et_path = c.get("etalon")
    if not et_path:
        print("Эталон не задан: проверка пропущена (для нового листа сначала нужен проверенный список).")
        return
    et = [r for r in json.load(open(et_path, encoding="utf-8"))["rooms"] if r["category"] != "Вентканал"]
    lab = np.load(OUT / "regions.npy")
    rooms = [r for r in jload("rooms_contours.json") if not r["fragment"]]
    x0, y0, _, _ = c["sheet"]["plan_area_pt"]

    def at(x, y, rad=8):
        px, py = int(round((x - x0) * K)), int(round((y - y0) * K))
        for r in range(0, rad * K):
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
run_all.py
python
"""Запуск этапов по номерам. Примеры:
  python run_all.py 1-3          модель стен, сверка размеров, флаги
  python run_all.py 4 --freeze   применить решения и зафиксировать стены v1.0
  python run_all.py 6-8          проёмы, контуры, типы
  python run_all.py 9-11         решения по помещениям, выдача, проверка по эталону
Папка проекта: переменная ROOMS_PROJECT (по умолчанию папка скриптов)."""
import sys

import s1_walls, s2_dimcheck, s3_flags, s4_apply, s6_openings, s7_contours, s8_classify
import s8b_type_review, s9_apply, s10_export, s11_validate

STEPS = {"1": s1_walls.run, "2": s2_dimcheck.run, "3": s3_flags.run,
         "4": lambda: s4_apply.run(freeze="--freeze" in sys.argv, force="--force" in sys.argv),
         "6": s6_openings.run, "7": s7_contours.run, "8": lambda: (s8_classify.run(), s8b_type_review.run()),
         "9": s9_apply.run, "10": s10_export.run, "11": s11_validate.run}

if __name__ == "__main__":
    arg = next((a for a in sys.argv[1:] if not a.startswith("--")), "1-3")
    lo, _, hi = arg.partition("-")
    for n in range(int(lo), int(hi or lo) + 1):
        if str(n) in STEPS:
            print(f"--- этап {n}")
            STEPS[str(n)]()