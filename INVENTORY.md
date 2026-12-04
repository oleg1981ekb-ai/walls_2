# INVENTORY

## Файлы проекта (рекурсивно, кроме out/ и .git/)
Найдено: 33 файла (без .git, без out)
Ожидалось 15 (14 .py + 1 .yaml) — НЕ НАЙДЕНЫ:
- common.py, s1_walls.py, s2_dimcheck.py, s3_flags.py, s4_apply.py,
  s6_openings.py, s7_contours.py, s8_classify.py, s8b_type_review.py,
  s9_apply.py, s10_export.py, s11_validate.py, review.py, run_all.py
- project.yaml

Найденные файлы (не относятся к списку 15):
.copier-answers.yml, .env.example, .gitignore, .kilo/*, .github/*,
.scratch/.gitkeep, AGENTS.md, Makefile, docs/SPEC.md,
docs/ARCHITECTURE.md, docs/adr/ADR-0001-initial-setup.md,
docs/adr/ADR-0002-state-mechanism.md, kilo.jsonc,
pyproject.toml, scripts/*.py, scripts/*.sh

Примечание: папка SPEC/ удалена; доменная спецификация — docs/SPEC.md
(см. AGENTS.md §1). project.yaml создаётся отдельно.

## Зависимости
Python: 3.15.2
pdfplumber: 0.11.11 — OK
PyYAML: 6.0.3 — OK
numpy: 2.5.5 — OK
Pillow (PIL): 13.0.0 — OK
openpyxl: 3.1.5 — OK
cv2 (opencv): ОТСУТСТВУЕТ

## pdftoppm
which pdftoppm: NOT FOUND

## Конфиг
project.yaml: НЕ СУЩЕСТВУЕТ — валидация пропущена

## Git
git status --short: чисто (нет изменений)

## Вывод
Проект кода (15 файлов) ОТСУТСТВУЕТ в рабочей директории.
Текущее содержимое — шаблон Spec-Driven Development (governance).