# INVENTORY

## Файлы проекта (рекурсивно, кроме out/ и .git/)
Найдено: 33 файла (без .git, без out)
Ожидалось 15 (14 .py + 1 .yaml) — ВСЕ НАЙДЕНЫ:
- common.py: 2267930cb0f51ec819efd6a417a9b1e5a517e342f2e1ccb6cc697ea1a47b94aa
- s1_walls.py: a6493616e12ba68c362f3213116f55debdb702cc1278edbd249f452b5b5812c8
- s2_dimcheck.py: e3f990803d5b84d5e2c026b36265f1643faa33f839c27b5778dc845da6c8fcb7
- s3_flags.py: de3698bbdca3113cbc5867d58429651d19eb8e001add3210ff0a7965a0ab3b47
- s4_apply.py: 16d59c08be8ff057ad19792dd8e2b7ef1bbea72633f11cfaf3c8c3eab4183151
- s6_openings.py: 8c2cba189af1e31630edb90de74831541444cbc6d68b7852295f0ed4e995b75e
- s7_contours.py: 45669aa80ed189bd1b7f8a9e4a08530d1801148a697799d660a0e54fd4ebe9d3
- s8_classify.py: f81bcabf4e49b26440306e6ffd032c48dad2e98c6fa5fea8454966c8f13f702d
- s8b_type_review.py: baab626ef0e0189a4de45b1c54e91e4ccfc8aac0563a1da3d510ecb7e35a49c2
- s9_apply.py: 8a21affa243473a3bd3f9f720b3f34f424cba7eff20a6b7601a0d44af81d9cc2
- s10_export.py: 0d5fa54bc82b97794582bf1abaae4e74c0bfdac8097389e5b9d6a24b3455007b
- s11_validate.py: 71c943363a2e194219636868bb949a34667f8b0162937151f7c245f1d4b1ab90
- review.py: 7c92a2982fa0b63989209665c4b677ac483f2c1327f30e3c3ad2b069af7bf9f5
- run_all.py: b9f5ca34240b4bd2550f885fc3d4e53f81ff367464aa1d91b6b85cda5a6efed7
- project.yaml: cfd67734885acdee44d930e2865c9d41e006f1a22693870959b9b9c634411f64
- test_stage1_apply.py: a206950451d0847d4096049c18d4e68e18586632fcddef0811d96a1fcf209e1a
- test_verify_journal.py: 8446ab49cdc5367adc0a9acd35b20b706d41dc2a2fe45db505f42f4e634d7d2c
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

## Вывод
Проект кода (15 файлов) ВЫНЕСЁН в src/walls_2/.
Tests: 13 passed (pytest tests/test_imports.py tests/test_stage1_apply.py tests/test_verify_journal.py)
Files: 15/15
spec=docs/SPEC.md sha256=6b61ccce64ade060a6278fcf63389ad9b77bc23dc09a2048ce5c34ca779f1e10
provenance=docs/provenance/rooms_pipeline_code.md sha256=5355bc7921c024e10bb3c790075c489d2c80e4a0614fbb067d9259815994bb02
tests=13 passed