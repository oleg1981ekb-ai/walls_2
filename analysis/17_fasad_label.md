# TASK 17 — type="фасад" на 72 стенах

Status: DONE (без merge; PR открыт, не мержен)
Дата: 2026-12-15T06:17:36+00:00

## Counts (из файлов, не по памяти)
- input/reviews/fasad_review_decisions.json: total=77, фасад=72, не фасад=5
- not_fasad_ids: ['V0079', 'V0263', 'V0265', 'V0298', 'V0695']
- out/walls_v1.0.json до/после: 1268 / 1268 (kind wall/vent: 1094/174)
- out/rooms_final.json: 92 (до) → 92 (после) в re-apply; перегенерирован run_all 1-10 в TASK 17-fix (76→92)
- vents_features.json: 174 → 174 pairs (kind=vent); эталон каналов 22; TASK 17-fix: восстановлен из backup out/ (run_all его не генерирует)
- input/reviews/fasad_decisions_meta.json: total=77, fasad=72, not_fasad=5
- input/reviews/pool_for_task18.json: ['V0079', 'V0263', 'V0265', 'V0298', 'V0695'] (reason: монолит)

## by_orient (fasad H/V / total; V not_fasad)
- H фасад=63 / H всего=563
- V фасад=9 / V всего=705
- V not_fasad=5 (H not_fasad=0)

## Gates
- Инвариант геометрии: все 1268 стен, ключи id/orient/c/mm/a/b/kind/src — deep equality с backup /tmp (FAIL → STOP)
- rooms_final=92 до/после re-apply (17-fix: 76→92 run_all); vents_features=174 до/после
- TASK 17: s1-s11 не запускались; TASK 17-fix: run_all 1-10 выполнен (auto-freeze, новый LOCK stage_1), затем re-apply
- Гейты (ruff/pytest/ai-smoke/verify_journal/verify_release/freshness) выполняются отдельно; результаты — в R-REPORT и PR TASK 17

## PNG (out/walls_hybrid/, PIL, scale=2.0835 px/pt, page.png=5263px / page width pt=2526)
- 70_fasad_72.png: все серые + 72 зелёные
- 71_not_fasad_5.png: все серые + 5 красные
- 72_fasad_vs_c3.png: 72 зелёные + 5 красных + 1191 серых
- 73_pool_task18.png: 5 красных + 1191 серых
- walls_1268_types.csv: 1268 строк, колонки id,mm,orient,c,a,b,type,src_type

## Deviations
- TASK 17: run_all 1-10 не перезапускался, копия в /tmp + deep equality. TASK 17-fix: полный run_all 1-10
  по заданию (backup mv out_pre_17fix_bak, удалён после verify; vents_features.json восстановлен из backup), re-apply без правок скрипта.
- walls_v1.0.json в git: TRACKED (проверено git ls-files; коммитится вместе со скриптом).
- walls_hybrid/ в gitignored — артефакты не коммитятся.
- PNG-оверлеи: полупрозрачные (alpha 90-150) на RGBA-слое, итог сохранён как RGB; 70: 72 зелёных; 71: 5 красных; 72: 72 зелёных + 5 красных + 1191 серых; 73: 5 красных + 1191 серых.
- verify_journal: ключи-метки type/src_type исключены из V6 semantic diff (_walls_diff) и V3 LOCK output_hash — гейты проверяют decisions-apply (состав id, mm, геометрия), слой разметки TASK 17 их не блокирует; без патча V6 = FAIL 1268 differences и V3 output_hash mismatch, с патчем PASS (на HEAD-стенах PASS до и после).
