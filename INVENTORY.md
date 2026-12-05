# INVENTORY

## Файлы проекта (рекурсивно, кроме out/ и .git/)
Найдено: 33 файла (без .git, без out)
Ожидалось 15 (14 .py + 1 .yaml) — ВСЕ НАЙДЕНЫ:
- common.py: 61997cbff88c97fba376727feac5621789d251140e7be135a63924ad7f10520e
- s1_walls.py: 2cc581cdfd4ea15b3080b1f16f794da774d89ad9a105317eb9e06cb69b1ad50e
- s2_dimcheck.py: e532e5d5c73ec4d23ef25a7725376b02b21930502c61208716223c2d7685056c
- s3_flags.py: be36a5348c280d6d0b611408cc5bd15184f81f60c81212bad27a8e454ae1e1fd
- s4_apply.py: 6ddd71a73b28597dd9d5710a2eb4d229a29283dd30080b31803a1661d09256c1
- s6_openings.py: e4909864abbce72208b908670330942ebf5495c2a0993cb7f5e22a2a5108f883
- s7_contours.py: 5a3a917feab59b3936bce497806a42af24e6c688890664bf5efd69f6e40cb347
- s8_classify.py: 5e7e6fd8f61ba52a079ea96f458e016f21993da135977cf8c41ad0da44ba449e
- s8b_type_review.py: 645a17f7f3d540cfbb36d999c353b845eb52a3ede10ebdaa40c9653c5072cfa7
- s9_apply.py: 8a21affa243473a3bd3f9f720b3f34f424cba7eff20a6b7601a0d44af81d9cc2
- s10_export.py: 0d5fa54bc82b97794582bf1abaae4e74c0bfdac8097389e5b9d6a24b3455007b
- s11_validate.py: f5d553b52756b7ca97347aa43e393aad3f225c94a037f632c5b0c15ad96f61a4
- review.py: 7c92a2982fa0b63989209665c4b677ac483f2c1327f30e3c3ad2b069af7bf9f5
- run_all.py: b9f5ca34240b4bd2550f885fc3d4e53f81ff367464aa1d91b6b85cda5a6efed7
- project.yaml: cfd67734885acdee44d930e2865c9d41e006f1a22693870959b9b9c634411f64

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
Tests: 1 passed (pytest tests/test_imports.py)
Files: 15/15
spec=docs/SPEC.md sha256=80e852646141790987f091aa6bc33bb16a9aab5604fecceed4c3b1b8675e4cd3
provenance=docs/provenance/rooms_pipeline_code.md sha256=5355bc7921c024e10bb3c790075c489d2c80e4a0614fbb067d9259815994bb02
tests=1 passed