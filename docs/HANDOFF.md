# HANDOFF — walls_2

## Где мы
- main = 75b6ab6, tag v1.5-vents-analysis (merge)
- Стадия: TASK 8a завершён (диагностика 174 vents), TASK 7c в работе (v2.0.0 RC)

## Ключевые файлы (читать первыми)
1. AGENTS.md, 2. docs/SPEC.md, 3. docs/HANDOFF.md, 4. analysis/VENTS_ANALYSIS.md

## Что сделано
- 11 тегов (v0.1..v1.5 + v2.0.0 RC after TASK 7c)
- 48 passed (45 + test_rebuild + 2 E2E freeze/manifest), verify_journal V1-V6, verify_release R1-R8
- SPA: tabs 1/3/4/5/6/7, undo (restore), rebuild, manifest, verify-release
- Backend: /api/stage/{n}, /api/decision (3-5), /api/passage, /api/undo, /api/rebuild, /api/build-manifest, /api/verify-release, /api/release-files, /api/freeze (6-7)
- Vents: 174 pairs (kind=vent, 360mm); 0/19 enclosed (4 walls) → pairs-подход опровергнут; нужен contour algorithm (8d) или human-in-loop (8c). analysis/VENTS_ANALYSIS.md

## Что осталось
- TASK 7c: test_rebuild_endpoint возвращён (real out/, backup+restore), E2E suite (decision→undo→verify, freeze→LOCK, manifest→release), SPEC/HANDOFF sync, tag v2.0.0 (release candidate)
- TASK 8d: vents contour algorithm (замкнутая 360mm-коробка, 4 стены) | 8c: SPA human-in-loop для 174 кандидатов
- TASK 9: held-out validation (второй лист)

## Правила
- Не в main, ветки feat/<N>-<name>
- R-REPORT — единственный формат отчёта
- Sample output обязателен (curl, pytest tail, git log)
