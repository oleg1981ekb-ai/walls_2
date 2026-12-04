# SPEC: подсчёт помещений по PDF-плану

## 1. Назначение и границы
Система считает помещения на PDF-плане: векторно извлекает стены, находит проёмы, выделяет комнаты и записывает принятые решения в неизменяемый журнал.
Система НЕ делает: BIM-моделирование, распознавание всех шрифтов, замену проектировщику в принятии архитектурных решений.

## 2. Решения, зафиксированные заранее
1. Стены хранятся ВЕКТОРОМ: walls_vN.json — источник правды; walls_vN.svg — для просмотра; растр (page.png, regions.npy) — только фон и промежуточная маска, НЕ результат.
2. Журнал решений append-only: out/stage_<n>/decisions.jsonl, поле prev = sha256 предыдущей записи.
3. LOCK на каждый этап: {stage, frozen_at, user, input_hash, output_hash, config_hash, decisions_count, deferred_count, diff{before,after,removed,added,changed}, forced, comment}.
4. MANIFEST на выпуске: хэши всех LOCK + pdf_sha256 + config_hash + code_version + подпись.
5. Флаг ОБЯЗАН не нести wall_ids и geom — иначе решение не меняет модель (это исправление текущего кода).
6. Тип помещения выбирается ИЗ СПИСКА (селект), а не «верно/неверно».
7. Открытый проход (passage=true) НЕ закрывается мостиком на этапе 7.
8. Гейт: нет флагов priority≤2 без решения; deferred ≤5%; --force требует comment ≥20 символов.
9. DoD шага = артефакт + LOCK + гейт пройден + журнал целостен + повторный прогон даёт тот же хеш.

## 3. Модель данных — JSON-схемы

### 3.1 wall
Обязательные поля: id (string, unique), vertices (array [number, number]).
Типы: id: string; vertices: array of [number, number].
Версия schema: 1.0

### 3.2 flag
Обязательные поля: stage (number), priority (integer ≥1), wall_ids (array of string), geom (object), user (string).
Типы: stage: number; priority: integer; wall_ids: array of string; geom: object; user: string; resolved (boolean optional); resolution (string optional).
Версия schema: 1.0

### 3.3 decision
Обязательные поля: stage (number), type (string), wall_ids (array of string), user (string), timestamp (string ISO).
Типы: stage: number; type: string; wall_ids: array of string; user: string; timestamp: string; prev (string sha256 optional).
Версия schema: 1.0

### 3.4 opening
Обязательные поля: id (string), wall_ids (array of string), geom (object), passage (boolean).
Типы: id: string; wall_ids: array of string; geom: object; passage: boolean.
Версия schema: 1.0

### 3.5 room
Обязательные поля: id (string), contours (array of array [number, number]), type (string из списка).
Типы: id: string; contours: array of array of [number, number]; type: string; area (number optional).
Версия schema: 1.0

### 3.6 LOCK
Обязательные поля: stage (number), frozen_at (string ISO), user (string), input_hash (sha256), output_hash (sha256), config_hash (sha256), decisions_count (integer), deferred_count (integer), diff {before (object), after (object), removed (array), added (array), changed (array)}, forced (boolean), comment (string).
Типы: stage: number; frozen_at: string; user: string; input_hash: string; output_hash: string; config_hash: string; decisions_count: integer; deferred_count: integer; diff: object {before,after,removed,added,changed}; forced: boolean; comment: string.
Версия schema: 1.0

### 3.7 MANIFEST
Обязательные поля: pdf_sha256 (sha256), config_hash (sha256), code_version (string), locks (array of string sha256), signature (string).
Типы: pdf_sha256: string; config_hash: string; code_version: string; locks: array of string; signature: string.
Версия schema: 1.0

### 3.8 RUN
Обязательные поля: run_id (string), started_at (string ISO), finished_at (string ISO), stages (array of number), decisions_total (integer).
Типы: run_id: string; started_at: string; finished_at: string; stages: array of number; decisions_total: integer.
Версия schema: 1.0

## 4. Этапы 0–7

Таблица соответствия SPEC-этап → модули кода:

| SPEC-этап | Название | Модули кода |
|-----------|----------|-------------|
| 0 | запуск | s1_walls.py, s2_dimcheck.py, s3_flags.py |
| 1 | стены | s3_flags.py, s4_apply.py |
| 2 | размеры | s2_dimcheck.py (опциональный просмотр) |
| 3 | проёмы | s6_openings.py |
| 4 | помещения | s7_contours.py |
| 5 | типы | s8_classify.py, s8b_type_review.py |
| 6 | сборка | s9_apply.py, s10_export.py |
| 7 | выпуск | s10_export.py, s11_validate.py |

### Этап 0 (запуск)
- вход: project.yaml (конфигурация).
- выход: — (процесс запуска, лог).
- что делает человек: выбирает PDF и запускает прогон.
- гейт: нет.
- DoD: процесс запуска завершается без ошибок; читается конфиг project.yaml.

### Этап 1 (стены)
- вход: исходный PDF (считается input_hash).
- выход: walls_vN.json, walls_vN.svg, page.png, regions.npy (промежуточная маска).
- что делает человек: проверяет извлечённые стены на живом плане.
- гейт: нет.
- DoD: walls_vN.json существует, валиден по schema 1.0; JSON — источник правды, SVG только для просмотра.

### Этап 2 (размеры)
- вход: walls_vN.json.
- выход: размеры помещений (результаты dimcheck).
- что делает человек: опциональный просмотр размеров.
- гейт: нет.
- DoD: размеры вычислены и сохранены (опционально).

### Этап 3 (проёмы)
- вход: walls_vN.json.
- выход: проёмы (opening: id, wall_ids, geom, passage).
- что делает человек: подтверждает/отклоняет найденные проёмы.
- гейт: нет.
- DoD: каждый проём имеет id, wall_ids, geom, passage; открытый проход (passage=true) не закрыт мостиком.

### Этап 4 (помещения)
- вход: walls_vN.json.
- выход: комнаты (room: id, contours, type).
- что делает человек: проверяет контуры комнат.
- гейт: нет.
- DoD: каждая комната имеет id, contours, type.

### Этап 5 (типы)
- вход: комнаты (stage 4).
- выход: типы комнат (из списка селект).
- что делает человек: выбирает тип комнаты из списка.
- гейт: тип помещения выбирается из списка, а не «верно/неверно».
- DoD: у каждой комнаты тип задан значением из справочника.

### Этап 6 (сборка)
- вход: артефакты этапов 0–5.
- выход: decisions.jsonl записи, LOCK этапа, сборные артефакты.
- что делает человек: фиксирует решение.
- гейт: нет флагов priority≤2 без решения; deferred ≤5%.
- DoD: артефакт + LOCK + гейт пройден + журнал целостен.

### Этап 7 (выпуск)
- вход: все артефакты предыдущих этапов.
- выход: MANIFEST, финальный экспорт (SVG/JSON), LOCK выпуска.
- что делает человек: утверждает выпуск.
- гейт: --force требует comment ≥20 символов; MANIFEST подписан.
- DoD: MANIFEST содержит хэши всех LOCK + pdf_sha256 + config_hash + code_version + подпись; повторный прогон даёт тот же хеш.

## 5. UX-требования
- один экран: слева живой план (зум/пан/слои), справа очередь по неуверенности;
- клавиатура первична (карта клавиш — таблица):

| Действие | Клавиша |
|----------|---------|
| навигация по плану (зум/пан) | стрелки, колёсико мыши |
| следующий флаг | Enter |
| подтвердить решение | пробел / клик |
| отложить (deferred) | D |
| Открыть проход | O |
| пакетное действие для однотипных флагов | Shift+клавиша |

- batch-действия для однотипных флагов;
- автосохранение на каждое действие (POST /api/decision → decisions.jsonl);
- возобновляемость (state.json с курсором);
- экран diff «что изменилось» перед фиксацией;
- стек: FastAPI + vanilla JS (SPA без сборки), локально, офлайн.

## 6. Формат хранения стен (явно)
- JSON — источник правды (walls_vN.json).
- SVG — просмотр, цвет по толщине, <title> с id.
- PNG — только фон, opacity 0.35, и он НЕ является результатом.
- Как посмотреть все «спасённые» стены: SVG в браузере / JSON в Excel-jq / приложение / diff v0↔vN.

## 7. DoD по шагам

| Шаг | Артефакт | Гейт | Ключевое условие |
|-----|----------|------|------------------|
| 0 | лог запуска | нет | запуск без ошибок |
| 1 | walls_vN.json, walls_vN.svg, page.png, regions.npy | нет | JSON — источник правды, растр только фон |
| 2 | размеры помещений | нет | размеры вычислены (опционально) |
| 3 | проёмы (opening) | нет | passage=true не закрыт мостиком |
| 4 | комнаты (room) | нет | у каждой комнаты id, contours, type |
| 5 | типы комнат (селект) | нет | тип из списка, а не «верно/неверно» |
| 6 | decisions.jsonl, LOCK | нет флагов priority≤2 без решения; deferred ≤5% | журнал целостен, повторный прогон — тот же хеш |
| 7 | MANIFEST, экспорт | --force требует comment ≥20 символов | MANIFEST подписан, все LOCK хешированы |

## 8. Открытые вопросы ко мне
1. Этап 2 (размеры) — включить в основной поток или оставить опциональным просмотром? Варианты: в основной поток / опционально.
2. Экспорт DXF — реализовывать сейчас или отложить на later? Варианты: сейчас / later.
3. Пользователь — один или несколько? Варианты: один / несколько.
