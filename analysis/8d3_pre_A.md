# TASK 8d-3-pre-A: A1 (внутри санузла) + чёрный блок — VERDICT: FAIL

## Подход (scripts/8d3_pre_A.py)
Только A1: кандидат A из 8d-1 внутри полигона санузла (18 шт., rooms_typed),
плюс фильтр «чёрный блок» по картинке архитектора (сплошной чёрный блок / толстые линии).

Шаг 1 — is_black_block для каждого из 88 A:
- black_ratio = доля пикселей page.png с яркостью < 50 внутри bbox A;
- has_black_fill = filled rect/curve с non_stroking_color=(0,0,0) и центром в bbox
  (rect: 0 заполненных на листе; curves: 3726 — проверяются оба типа);
- max_linewidth = max linewidth двух самых длинных исходных линий, пересекающих bbox;
- is_black_block = (has_black_fill AND black_ratio > 0.4) OR (max_linewidth ≥ 0.7).

Шаг 2 — A1: iou_of_A = inter(A_bbox_mask, bath_polygon_mask)/A_mask > 0.5
(растеризация K=2, как s7) AND area_m2 < 0.5 AND is_black_block.
Шаг 3 — adjacent (bonus): для MISSING — не-A1 кандидаты с bbox-gap ≤ 100 мм до санузла.
Шаг 4 — sanity: OK (1 A1) / MISSING (0) / OVER (2+) по каждому из 18 санузлов.

## Counts
```
A_total=88 → is_black_block=71 → A1_inside=1
has_black_fill=13;  max_linewidth≥0.7: 71;  black_ratio>0.4: 0
```

Состав is_black_block: срабатывает только ветка max_linewidth ≥ 0.7 (71/88 —
bbox ограничена обычной стеной 0.72pt, т.е. фильтр почти не фильтрует).
Ветка сплошной заливки мертва: black_ratio > 0.4 не достигнут ни одним A
(max 0.398, медиана 0.146) — сплошных чёрных блоков среди кандидатов A нет.

Ключевая проверка: БЕЗ black-фильтра внутри санузлов (iou > 0.5, area < 0.5)
лежит тоже ровно 1 кандидат из 88 (A-053, R021, iou=0.62). Провал не в фильтре:
кандидаты A просто не находятся внутри санузлов — 8d-1 отбирал их по близости
(<3 м), и они лежат СНАРУЖИ (ниши/глифы соседних помещений, см. adjacent ниже).

## Sanity check по 18 санузлам
- OK (1 A1) = 1: R021 (A-053)
- MISSING (0) = 17: R017 R018 R019 R020 R022 R024 R025 R026 R027 R028 R029 R043 R053 R054 R055 R056 R057
- OVER (2+) = 0
- adjacent_A для MISSING (bbox-gap ≤ 100 мм): R017→2, R018→3, R019→5, R020→2, R022→3,
  R024→0, R025→4, R026→3, R027→2, R028→2, R029→0, R043→0, R053→0, R054→2, R055→0,
  R056→3, R057→3 (детали — bathrooms_audit.csv, колонка note)

## Визуализация (out/vents_review/, gitignored)
- 08_bathrooms_audit.png — 18 санузлов цветом (зелёный OK / красный MISSING), номера+статусы
- 09_A1_inside.png — единственный A1 (синий, A-053 в R021), контуры санузлов
- 10_A1_black_zoom.png — zoom A-053 в полном контрасте (чёрного блока нет: заливка частичная)
- 11_bathrooms_missing.png — 17 MISSING красным + adjacent counts

## CSV
- A1_inside.csv — 1 строка: A-053, R021, area 0.115, black_ratio 0.184,
  has_black_fill=True, lw 0.72/0.72, iou_of_A 0.619
- bathrooms_audit.csv — 18 строк: status/A1_ids/adjacent_A_count/note

## VERDICT: FAIL (N_OK = 1 < 12)
A1-гипотеза не работает на кандидатах 8d-1: внутри санузлов — 1 из 88.
«Чёрный блок» как сплошная заливка отсутствует (0/88 с ratio > 0.4);
ветка linewidth ≥ 0.7 не discriminating (71/88). Рекомендация: STOP по A1/A;
остаётся 8c (human-in-loop). Если архитектор видел чёрный блок на картинке —
этот объект не входит в множество A: нужен отдельный детектор заливок
(filled curves 300–500 мм из подхода B — там 76 шт., тоже проверены в 8d-1).
