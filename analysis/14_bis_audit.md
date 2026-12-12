# TASK 14-bis: аудит 1271 vs 1268 (walls_v0 → walls_v1.0)

## Counts (Шаг 1)
- out/walls_v0.json: 1271 (ожидаем 1271) — PASS, id уникальны (1271)
- out/walls_v1.0.json: 1268 (ожидаем 1268) — PASS, id уникальны (1268)
- out/stage_1/LOCK diff: {before: 1271, after: 1268, removed: 3, added: 0, changed: 0}
- out/stage_1/decisions.jsonl: 3 записи — F0085, F0086, F0087
- actions: not_wall ×3; LOCK.comment: «D2 test: 3 short_wall removed (F0085-F0087 removed, v1.0=1268)»

## Аудит (Шаг 2)
- removed_ids = walls_v0 − walls_v1.0 (by id) = [V0023, V0025, V0028]
- added_ids = [] — ничего не добавлено молча
- target_wall_ids из decisions = [V0023 (F0085), V0025 (F0086), V0028 (F0087)]
- payload.remove совпадает с subject.wall_ids в каждой записи
- removed_ids == target_wall_ids: ДА (точное равенство множеств)
- INVENTORY подтверждает: d1_audit F0001–F0003 → F0085–F0087, wall_ids preserved V0023/V0025/V0028

## VERDICT: OK — НЕ БАГ
- 1271→1268 = 3 стены удалены осознанно (D1/D2, not_wall по short_wall флагам F0085–F0087).
- Шаги 3–4 не выполняются: walls_v0=1271 эталону; LOCK.removed=3; ids совпадают.
- s1_walls и s4_apply корректны в этом переходе; фикс не требуется.

## Артефакты
- Аудит read-only: код не изменён, v1 out/ не тронут (rooms_final sha256=852741e4…).
