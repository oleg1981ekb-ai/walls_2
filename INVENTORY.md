# INVENTORY

## Файлы проекта (рекурсивно, кроме out/ и .git/)
Найдено: 40 файлов (без .git, без out)
Ожидалось 15 (14 .py + 1 .yaml) — ВСЕ НАЙДЕНЫ:
- app.py: 66edfbcd07abebbb098b707a8f2a9d943194af5f679ec7ec9d8ec0f403d03ed3
- common.py: be412c9e9510f13d5556322c76e7fe2c5468734c33e0747d199d60e720fc5299
- s1_walls.py: 19018b346280d4285e74b89ba1d838fe4a07cd9b522e470e5af5f380b10e0a8a
- s2_dimcheck.py: 08f173f499a6c6d3cc94e44d38dc43d29948887be36478e00213b81a497f7030
- s3_flags.py: 0ccd0d735c1f7728fb1e2cdfc621e058c574c0accabb1893f0f5b8a3f7058a7d
- s4_apply.py: e9101b5f20f33b38c10e5d6eae6d69e9bffee0d8d08cfeefee7fa5a5b5ca7022
- s6_openings.py: 8c2cba189af1e31630edb90de74831541444cbc6d68b7852295f0ed4e995b75e
- s7_contours.py: 45669aa80ed189bd1b7f8a9e4a08530d1801148a697799d660a0e54fd4ebe9d3
- s8_classify.py: f81bcabf4e49b26440306e6ffd032c48dad2e98c6fa5fea8454966c8f13f702d
- s8b_type_review.py: baab626ef0e0189a4de45b1c54e91e4ccfc8aac0563a1da3d510ecb7e35a49c2
- s9_apply.py: 8a21affa243473a3bd3f9f720b3f34f424cba7eff20a6b7601a0d44af81d9cc2
- s10_export.py: 0d5fa54bc82b97794582bf1abaae4e74c0bfdac8097389e5b9d6a24b3455007b
- s11_validate.py: c7310cb89a3eea6a409fac73353f62c2a8b0b245de2c2b1d1873c41c612cc239
- review.py: 7c92a2982fa0b63989209665c4b677ac483f2c1327f30e3c3ad2b069af7bf9f5
- run_all.py: b9f5ca34240b4bd2550f885fc3d4e53f81ff367464aa1d91b6b85cda5a6efed7
- project.yaml: cfd67734885acdee44d930e2865c9d41e006f1a22693870959b9b9c634411f64
- test_stage1_apply.py: a206950451d0847d4096049c18d4e68e18586632fcddef0811d96a1fcf209e1a
- test_verify_journal.py: 8446ab49cdc5367adc0a9acd35b20b706d41dc2a2fe45db505f42f4e634d7d2c
- test_app.py: 8fb3d0c7a86ae695ea4e6188e858f060d3a01a5b5de851ca876dff35a93ce666
- test_verify_release.py: c3163049db4a8d34b4f34047824b56ceb388774f5240263598c56608070c0947
- tests/conftest.py: 05553dcabb74274eaf75492cf74ea14851a79fab4efb62ee46825d8a0cbb9ca5
- pyproject.toml: 4cc5cba63b10d6c000522525689af15eae9da5149cf3931e60d7512104652543
- scripts/verify_journal.py: 3520773d7c19ebe3d1fe2b1bd4896004942a0aa05ff8f04285d510579aac2142

## ADR (Architecture Decision Records)
- ADR-0001-initial-setup.md: (существующий, не изменялся)
- ADR-0002-state-mechanism.md: (существующий, не изменялся)
- ADR-0003-wall-data-model.md: e53fa5605ef33ad62ca8257295c5a629a600f85ce3294bf4e5b78278f09b953d
- ADR-0004-quality-gate-location.md: 1a0acf24eba2f1d8379510bf5610fb30763bbe55678859ec0485156ccb00abec
- ADR-0005-passage-detection-scope.md: 911e910c1c8bbb1d70915449f11e4cb2e4fc2ab3938b239e303329cece1c3825

Примечание: папка SPEC/ удалена; доменная спецификация — docs/SPEC.md
(см. AGENTS.md §1). project.yaml создан в корне с относительными путями.

## Зависимости
Python: 3.15.2
pdfplumber: 0.11.11 — OK
PyYAML: 6.0.3 — OK
numpy: 2.5.5 — OK
Pillow (PIL): 13.0.0 — OK
openpyxl: 3.1.5 — OK
cv2 (opencv): 5.1.0 — OK

## pdftoppm
which pdftoppm: NOT FOUND

## Конфиг
project.yaml: СУЩЕСТВУЕТ — paths: sheet.pdf=input/sheet.pdf, etalon=input/etalon_82.json

## Git
git status --short: 1 untracked (.vscode/)

## out/ — политика аудита (SPEC §2.2)
- out/stage_*/decisions.jsonl + out/stage_*/LOCK + out/walls_v1.0.json/svg — tracked
- out/stage_*/events.jsonl, out/stage_*/state.json, out/*.png, out/*.json (regen), out/walls_v0.* — gitignored
- out/stage_0/events.jsonl — tracked (kickoff audit)
- out/journal.jsonl (legacy flat) — удалён
- d1_audit: F0001-F0003 (D1, walls_review_decisions.json) → F0085-F0087
  (legacy_import 2026-12-06T13:22:59, session=legacy_import);
  wall_ids preserved: V0023, V0025, V0028; LOCK.diff.removed=3;
  see TASK 5 V6 (semantic verify) + original_flag_id
- release_1_0_mvp: out/release/MANIFEST.json, 75 rooms, 209 openings,
  77 contours, 77 typed, 1 LOCK (stage_1), verified=0
- known_limitations: corridors=0, shafts=0, staircase 58.76 m²

## Вывод
Проект кода (15 файлов) ВЫНЕСЁН в src/walls_2/ + app.py (FastAPI).
Tests: 24 passed (pytest tests/test_imports.py tests/test_stage1_apply.py tests/test_verify_journal.py tests/test_app.py tests/test_verify_release.py)
Files: 15/15 + app.py + test_app.py + conftest.py + test_verify_release.py
spec=docs/SPEC.md sha256=bcc13f4e5219256f38d3db2a579ce0beca29ee2d8e6567cd432771d0e986dcf0
provenance=docs/provenance/rooms_pipeline_code.md sha256=5355bc7921c024e10bb3c790075c489d2c80e4a0614fbb067d9259815994bb02
tests=24 passed