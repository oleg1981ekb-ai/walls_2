# TASK 13-pre: классификация линий PDF (page_004)

## Метод
- Источник: pdfplumber `page.lines` (48103), `extract_words()` 420 слов. Ключи: `linewidth`,
  `stroking_color`, `dash` (у всех 48103 линий dash=None — dashed-ветка мертва на этом PDF).
- Порядок правил: hatch (len<20pt, lw<0.3) → text (len<30, lw<0.3) →
  dimension (lw<0.4, len>30, слово в <20pt или dashed) → wall (lw>=0.48, solid, len>=50) →
  symbol (lw>=0.48, len<50) → unknown. Near-text: пространственный хэш слов, ячейка 60pt.
- Vent-проверка: для каждого kind=vent из walls_v1.0 (174) source pair = линии на
  `c ± 180мм` (s1 find_pairs), допуск из cfg, перекрытие ≥ min_overlap; категория — ближайшей.

## Counts (total = 48103 page.lines)
- wall: 469 (1.0%)
- dimension: 16 (0.0%)
- text: 6 (0.0%)
- hatch: 38111 (79.2%)
- symbol: 9386 (19.5%)
- unknown: 115 (0.2%)

## 174 kind=vent: real_pairs = 0, false_pairs = 174
- distribution: not_found+symbol 51, symbol+symbol 42, not_found+not_found 29,
  unknown+unknown 13, symbol+wall 12, symbol+unknown 10, not_found+wall 7,
  not_found+unknown 4, symbol+text 2, dimension+symbol 2, dimension+dimension 1,
  dimension+not_found 1.
- not_found у 92 пар хотя бы с одной стороны: source s1 строил также из рёбер rects
  и звеньев curves (raw_segments), а не только page.lines; плюс merge_pairs сдвигает центр.

## Визуал (out/lines_classification/)
- 24_all_lines: все 48103 серым — план читается, масса микролиний (текст/штриховка/символы).
- 25_wall_lines: wall (469, чёрные) — редкие короткие фрагменты; зелёный walls_v1.0 (1268)
  доминирует. Overlay НЕ совпадает: стены в классификации почти отсутствуют.
- 26_dimension_lines: 16 линий, пусто — размерных линий правилом не нашлось (слова ≠ рядом).
- 27_text_lines: 6 линий — пусто: контуры букв ушли в hatch (79.2%, len<20).
- 28_hatch_lines: 38111 жёлтых микролиний повсюду — текст, штриховка, мебель, растровые обломки.
- 29_symbol_unknown: symbol 9386 красных коротких толстых отрезков (в т.ч. фрагменты стен
  <50pt и решётки вентов) + unknown 115 серых.

## Wall check
- 25_wall vs walls_v1.0: визуально НЕ совпадает (нет). wall=469 при ожидаемых ~2000–2800
  (1268 стен × 2 source lines); стены в PDF разбиты на отрезки <50pt (проёмы/стыки) и
  попадают в symbol. Scale: 50pt ≈ 1760мм — порог длины режет настоящие стены.

## VERDICT: ГРЯЗНАЯ (классификация заданными правилами не чистая)
- wall 469 (1.0%) ≠ ~2000–2800; real_pairs 0/174; dimension/text почти пусты.
- По дереву TASK: не ветка «чистая» и не «wall работает»; ближайший вывод — STOP:
  рефактор s1_walls на этой классификации не делать, vents не трогать (8c/grids готовы).
- Причина измерена, не предположение: hatch поглощает микролинии, symbol поглощает
  короткие толстые фрагменты стен и вентрешёток; dash в PDF отсутствует как свойство.
- Backlog (если возвращаться): длина в мм с сегментацией-склейкой коллинеарных отрезков
  ДО классификации, rects/curves в пул примитивов, размерные линии — по паттерну
  «тонкая длинная + стрелки/цифры», а не только близость слов.

## Артефакты
- scripts/13_pre_classify.py; out/lines_classification/{24..29 PNG, lines_classified.csv,
  vents_174_categories.csv} (gitignored). Pipeline s1–s11 не изменён.
