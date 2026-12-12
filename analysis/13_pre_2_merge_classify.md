# TASK 13-pre-2: склейка коллинеарных → классификация merged-линий

## Подход
- Источник: только `page.lines` (page_004), как Шаг 1 TASK. Strokes → категория по
  linewidth (thick>=0.48 / medium>=0.40 / thin) → merge коллинеарных интервалов
  (группа orient+round(pos), склейка при overlap или gap<2pt) → cat merged по
  majority source strokes (thick>=50%, иначе medium>=50%, иначе thin).
- Отступления: h-интервал по x0..x1 (конвенция s1); диагонали (11579) в strokes
  учтены, но из merge исключены; ключи pdfplumber (`linewidth`).
- Гейты: V2 — одиночная M_thick (~c, ≥80% интервала) на walls_v1.0; V3 — vent-пара
  по c±mm/2, обе стороны merged_thick с покрытием ≥80%.

## Counts
- total_strokes=48103: thick=9855 (20.5%), medium=0, thin=38248, diag=11579.
  (medium пуст: linewidth в PDF дискретен — 0.24 / 0.48 / 0.72 / 0.96…)
- merged_total=14580: thick=3302, medium=0, thin=11278.
- M_thick_total_length_pt=76321 (~2687 м при 35.2 мм/pt — суммарно с дублями пар).

## Gate V2: M_thick vs walls_v1.0 (1268)
- count_matched=267/1268 = 21.1% (>=80%? НЕТ) — FAIL.
- Дополнительные пробы (та же выборка merged): centerline union>=80% — 274 (21.6%);
  пара по c±mm/2, union>=80% обе стороны — 184 (14.5%). Геометрия не спасает.

## Gate V3: 174 kind=vent (walls_v0)
- real_pairs (thick+thick)=32, false_pairs=142 (>=15? ДА) — PASS (в 13-pre было 0).
- distribution: thick+thick 32, not_found+thick 46, thick+thin 16,
  not_found+thin 6, not_found+not_found 74.

## Визуал (out/lines_merged/)
- 30_all: 14580 merged серым — план читается, склейка сработала (48103→14580).
- 31_wall+v1: чёрные M_thick — фрагменты вдоль стен; зелёные walls_v1.0 доминируют,
  многие стены без чёрного покрытия. Совпадение частичное, не ≥80%.
- 32_thin (11278 синих): размеры/текст/штриховка — ожидаемо много.
- 33_medium: пусто (medium=0 в исходных linewidth).
- 34_thick_vs_v1: красные thick vs зелёные v1 — расхождение видно повсюду.
- 35_vent_pairs: 32 зелёных real против 142 красных коротких сегментов.

## Причина V2-fail (измерена, не гипотеза)
- s1_walls строил пары из raw_segments = page.lines + рёбра rects + звенья curves.
  Вне page.lines остаётся большинство source-сегментов стен: даже union-проба по
  центру даёт лишь 21.6% покрытия. Склейка не виновата — пул примитивов неполон.

## VERDICT: ГРЯЗНАЯ → STOP (V2=21.1% < 80%, хотя V3=32 ≥ 15)
- По дереву TASK: V2<0.80 → ГРЯЗНАЯ, рефактор s1_walls не делать.
- Прогресс vs 13-pre: real_pairs 0→32 (merge работает для вентов), но стены
  из одних page.lines не восстанавливаются.
- Backlog (новый пул, не этот гейт): strokes из lines+rects+curves (s1 raw_segments
  целиком) → та же склейка → повтор V2/V3. Это отдельная задача, не 13-pre-2.

## Артефакты
- scripts/13_pre_2_merge_classify.py; out/lines_merged/{30..35 PNG, merged_lines.csv,
  vents_174_merged.csv} (gitignored). Pipeline s1–s11 не изменён.
