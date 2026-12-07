# HANDOFF — walls_2

## Где мы
- main = 25140e9, tag v1.4-ux-complete
- Стадия: все TASK 1..7b-3 завершены, MVP + UX ready

## Ключевые файлы (читать первыми)
1. AGENTS.md, 2. docs/SPEC.md, 3. INVENTORY.md, 4. docs/adr/

## Что сделано
- 9 тегов (v0.1..v1.4)
- 45 passed, verify_journal V1-V6, verify_release R1-R8
- SPA: tabs 1/3/4/5/6/7, undo, rebuild, manifest, verify-release
- Backend: /api/stage/{n}, /api/decision (3-5), /api/passage, /api/undo

## Что осталось
- TASK 8: vents (174 vs ~22 эталон, A: фильтр | D: human-in-loop)
- TASK 7c: test_rebuild +1 → 46, E2E suite, tag v2.0.0

## Правила
- Не в main, ветки feat/<N>-<name>
- R-REPORT — единственный формат отчёта
- Sample output обязателен (curl, pytest tail, git log)