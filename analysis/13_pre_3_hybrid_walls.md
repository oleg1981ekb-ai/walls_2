# TASK 13-pre-3: гибридная классификация стен (linewidth + fill + hatch)

## Подход
- 3 сигнала на каждую стену walls_v1.0 (факт: 1268 после D1, не 1271 — 14-bis OK):
  A = max linewidth source lines у граней c±mm/2 (thick>=0.48);
  B = fill rect/curve пересекает wall bbox ±10pt; C = 5+ коротких объектов в bbox ±5pt.
- Голосование 2-of-3: count>=2 → confirmed, иначе suspect. Soft mode: pipeline не тронут.
- Индексы: A — bisect по осевым линиям; C — хэш центров коротких объектов (семантика та же).

## Counts
- total = 1268 (walls_v1.0 факт; в TASK везде 1271 — расхождение по 14-bis учтено)
- confirmed = 1201 (94.7%), suspect = 67 (5.3%)
- A: thick=1082, thin=97, unknown=89; B True=1141 (90.0%); C True=1219 (96.1%)
- by_mm confirmed/suspect: 100: 259/12, 120: 217/10, 180: 177/20, 200: 293/13,
  360: 163/11 (vent), 400: 92/1
- signals distribution (A,B,C) топ: (T,T,T)=973, (F,T,T)=126, (T,F,T)=69,
  (F,F,T)=51, (T,T,F)=33, (F,T,F)=9, (T,F,F)=7

## Gate V2b
- confirmed >= 70%: ДА (94.7%)
- confirmed + suspect = 1268: ДА (никто не потерян)
- Rooms-проверка (§5, backup/restore): только confirmed (1201) → run_all 7-10 →
  rooms_final=83 (полный набор: 92 с вентами; v1 файл: 76). Δ=9 комнат —
  suspect сегменты участвуют в контурах (не чистый мусор).

## Оговорки (измерены)
- B и C насыщены: True у 90%/96% стен — fill/hatch есть почти у каждой стены,
  включая подозреваемые размерные. 2-of-3 почти всегда ≥2 за счёт B+C.
- Ожидавшийся «мусор ~30%» не изолирован: suspect всего 5.3%. Классификатор
  подтверждает почти всё — дискриминативность слабая, гейт пройден «широко».
- 37_suspect визуально: сегменты по периметру/осям выглядят настоящими стенами.

## VERDICT: ЧИСТАЯ по формальному гейту V2b (94.7% >= 70%) — с оговорками выше
- По дереву TASK: ЧИСТАЯ → кандидат TASK 13-soft (confidence field, parallel run).
- Рекомендация исполнителя: решение за Архитектором после визуала 36/37/41 —
  если suspect = настоящие стены, пороги B/C ужесточить (hatch>=3 не поможет,
  наоборот; нужен fill-engulfment вместо intersect и hatch-плотность на длину).

## Визуальная проверка (для архитектора)
- 36_confirmed.png: 1201 зелёных на фоне плана, suspect серым почти не виден.
- 37_suspect.png: 67 красных сегментов по периметру и осям.
- 38_overlay_v1.png: зелёные confirmed поверх синих walls_v1.0 — почти совпадают.
- 39_fill_vs_walls.png: жёлтые fill-прямоугольники повсюду + зелёные стены.
- 40_hatch_vs_walls.png: оранжевые точки hatch почти в каждом bbox.
- 41_confidence_zoom.png: 2 confirmed + 2 suspect крупнейших, с подписями сигналов.

## Артефакты
- scripts/13_pre_3_hybrid_walls.py; out/walls_hybrid/{36..41 PNG, walls_1271_confidence.csv,
  walls_1271_summary.csv} (gitignored). v1 out/ восстановлен (rooms_final sha 852741e4…).
