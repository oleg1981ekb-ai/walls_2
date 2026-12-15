# SPEC: подсчёт помещений по PDF-плану
**Version: 1.1**

## 1. Назначение и границы
Система считает помещения на PDF-плане: векторно извлекает стены, находит проёмы, выделяет комнаты и записывает принятые решения в неизменяемый журнал.
Система НЕ делает: BIM-моделирование, распознавание всех шрифтов, замену проектировщику в принятии архитектурных решений.
`docs/provenance/rooms_pipeline_code.md` — provenance-артефакт, не SoT.

## 2. Решения, зафиксированные заранее
1. Стены хранятся ВЕКТОРОМ: walls_vN.json — источник правды; walls_vN.svg — для просмотра; растр (page.png) — только фон; regions.npy — промежуточная маска этапа 4, НЕ результат.
2. Журнал решений append-only: out/stage_<n>/decisions.jsonl, поле prev = sha256 предыдущей записи.
3. LOCK на каждый этап: {stage, frozen_at, user, input_hash, output_hash, config_hash, decisions_count, deferred_count, diff{before,after,removed,added,changed}, forced, comment}. config_hash — sha256 канонического JSON §3.10, проверяется verify_journal.py.
4. MANIFEST на выпуске: хэши всех LOCK + pdf_sha256 + config_hash + code_version + подпись.
5. Флаг ОБЯЗАН нести wall_ids и geom.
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
Обязательные поля: id (string), type (string), priority (integer ≥1),
x (number), y (number), wall_ids (array of string), geom (object),
text (string), schema (integer =1).
Типы: id: string; type: "dim_no_wall" | "junction_gap" | "short_wall";
priority: 1 | 2 | 3; x, y: number (pt); wall_ids: array of string
(может быть пустым, если стены нет); geom: object (для dim_no_wall —
{point:[x,y], span_mm:int, end_idx:0|1}; для junction_gap —
{p:{...}, q:{...}, gap_mm:int}; для short_wall — {orient,c,mm,a,b});
text: string; schema: 1.
Версия schema: 1.0
(убраны stage и user — флаг генерирует программа, не человек)

### 3.3 decision
Обязательные поля: schema (integer =1), stage (number), user (string),
ts (string ISO 8601), subject (object {kind, id, wall_ids}),
action (string), payload (object), session (string).
Опционально: prev (string sha256 — предыдущая запись цепочки).
Типы: schema: 1; stage: number; user: string; ts: string;
subject: {kind: "flag"|"wall"|"room", id: string, wall_ids: array of string};
action: "keep"|"not_wall"|"add_wall"|"thickness"|"defer"|... ;
payload: object (содержит remove/add/mm/id, специфично для action);
session: string; prev: string|null.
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
Обязательные поля: stage (number), frozen_at (string ISO), user (string), input_hash (sha256), output_hash (sha256), config_hash (sha256), decisions_count (integer), deferred_count (integer), diff {before (integer count), after (integer count), removed (integer count), added (integer count), changed (integer count)}, forced (boolean), comment (string).
Типы: stage: number; frozen_at: string; user: string; input_hash: string; output_hash: string; config_hash: string; decisions_count: integer; deferred_count: integer; diff: object {before,after,removed,added,changed} integer count; forced: boolean; comment: string.
Версия schema: 1.0

### 3.7 MANIFEST
Обязательные поля: pdf_sha256 (sha256), config_hash (sha256), code_version (string), locks (array of string sha256), signature (string).
Типы: pdf_sha256: string; config_hash: string; code_version: string; locks: array of string; signature: string.
Версия schema: 1.0

### 3.8 RUN
Обязательные поля: run_id (string), started_at (string ISO), finished_at (string ISO), stages (array of number), decisions_total (integer).
Типы: run_id: string; started_at: string; finished_at: string; stages: array of number; decisions_total: integer.
Версия schema: 1.0

### 3.9 state
Обязательные поля: run_id (string), stage (number), cursor_position (object), timestamp (string ISO).
Типы: run_id: string; stage: number; cursor_position: object; timestamp: string ISO.
Версия schema: 1.0

### 3.10 config
Обязательные поля: project_name (string), description (string), version (string), component_refs (array of string).
Типы: project_name: string; description: string; version: string; component_refs: array of string.
Версия schema: 1.0

## 4. Этапы 0–7

Нумерация run_all 3-7 = модули кода (s3, s4, s6, s7), не SPEC-этапы.
SPEC-этап 3 (проёмы) = модуль s6_openings. Не путать.

Таблица соответствия SPEC-этап → модули кода:

| SPEC-этап | Название | Модули (исполняются на этапе) | Артефакты, читаемые на этапе |
|-----------|----------|-------------------------------|------------------------------|
| 0 | kickoff: авторазбор | s1_walls.py | project.yaml, исходный PDF |
| 1 | стены | s4_apply.py | walls_vN.json, page.png |
| 2 | размеры | s2_dimcheck.py | walls_vN.json |
| 3 | проёмы | s6_openings.py | walls_vN.json, page.png |
| 4 | помещения | s7_contours.py | walls_vN.json |
| 5 | типы | s8_classify.py, s8b_type_review.py | комнаты (этап 4) |
| 6 | сборка | s9_apply.py | артефакты этапов 0–5 |
| 7 | выпуск | s10_export.py, s11_validate.py | все артефакты этапов 0–6 |

Модули исполняются один раз на своём этапе, дальше — только чтение.

Sequencing `run_all` (TASK 10): этапы ≥6 читают `walls_v1.0.json` (продукт freeze этапа 1/s4). Если диапазон включает этап 4 и этап ≥6, а `--freeze` не задан, `run_all` сам выполняет этап 4 с auto-freeze (`--freeze --force`, comment авторасширяемый, LOCK `forced=true`) — это dry-run удобство для новых листов; явный `--freeze` без `--force` гейт не обходит. Перед этапом ≥6 проверяется наличие `walls_v1.0.json`, иначе понятная ошибка вместо traceback (TASK 9 finding: чистый `1-7` без freeze падал на этапе 6).

### Этап 0 (kickoff: авторазбор)
- вход: project.yaml (конфигурация), исходный PDF.
- выход: walls_vN.json, walls_vN.svg, page.png.
- что делает человек: выбирает PDF, подтверждает запуск авторазбора стен.
- гейт: нет.
- DoD: авторазбор завершается без ошибок; читается конфиг project.yaml; walls_vN.json валиден по schema 1.0.

### Этап 1 (стены)
- вход: walls_vN.json, page.png (артефакты этапа 0/kickoff).
- выход: подтверждённые стены / правки в walls_vN.json.
- что делает человек: проверяет и правчит извлечённые стены на живом плане.
- гейт: нет.
- DoD: стены верифицированы человеком; walls_vN.json валиден по schema 1.0; JSON — источник правды, SVG только для просмотра.

### Этап 2 (размеры)
- вход: walls_vN.json.
- выход: размеры помещений (результаты dimcheck).
- что делает человек: опциональный просмотр размеров.
- гейт: нет.
- DoD: размеры вычислены и сохранены (опционально).

### Этап 3 (проёмы)
- вход: walls_vN.json, page.png (для визуальной проверки проёмов).
- выход: проёмы (opening: id, wall_ids, geom, passage).
- что делает человек: подтверждает/отклоняет найденные проёмы.
- гейт: нет.
- DoD: каждый проём имеет id, wall_ids, geom, passage; открытый проход (passage=true) не закрыт мостиком; wide gap (без отметки) → passage=true; ручная пометка через POST /api/passage → openings.json §3.4.

### Этап 4 (помещения)
- вход: walls_vN.json.
- выход: комнаты (room: id, contours, type), regions.npy (промежуточная маска).
- что делает человек: проверяет контуры комнат.
- гейт: нет.
- DoD: каждая комната имеет id, contours, type.

### Этап 5 (типы)
- вход: комнаты (этап 4).
- выход: типы комнат (из списка селект).
- что делает человек: выбирает тип комнаты из списка.
- гейт: тип помещения выбирается из списка, а не «верно/неверно».
- DoD: у каждой комнаты тип задан значением из справочника.

### Этап 6 (сборка)
- вход: артефакты этапов 0–5.
- выход: decisions.jsonl записи, LOCK этапа, сборные артефакты (rooms_final через POST /api/rebuild).
- что делает человек: фиксирует решение (SPA таб 6, API /api/stage/6).
- гейт: нет флагов priority≤2 без решения; deferred ≤5%.
- DoD: артефакт + LOCK + гейт пройден + журнал целостен; POST /api/rebuild пересобирает rooms_final (s9_apply + s10_export) после merge/exclude.

### Этап 7 (выпуск)
- вход: все артефакты предыдущих этапов.
- выход: MANIFEST, финальный экспорт (SVG/JSON), LOCK выпуска (SPA таб 7, API /api/stage/7, POST /api/build-manifest, GET /api/verify-release, GET /api/release-files).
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

- автосохранение на каждое действие (POST /api/decision → decisions.jsonl);
- возобновляемость (state.json с курсором);
- экран diff «что изменилось» перед фиксацией;
- стек: FastAPI + vanilla JS (SPA без сборки), локально, офлайн.
- API: POST /api/decision — payload соответствует схеме §3.3 (decision); валидируется LOCK и журнал.
- POST /api/passage {opening_id, user} → помечает openig.passage=true в openings.json §3.4.
- O — открытый проход: action="passage_pending" (TASK 5 → /api/passage → openings.json §3.4).
- GET /api/stage/{n} (n=1,3,4,5,6,7) — состояние этапа и очередь решений (SPA tabs 1/3/4/5/6/7).
- POST /api/undo {stage, subject_id} — append-only компенсирующая запись (action="undo", payload.undoes); undo возвращает предмет в очередь (decision→undo→verify, TASK 7b-3/7c).
- POST /api/rebuild — пересборка rooms_final (s9_apply + s10_export) после merge/exclude этапа 6.
- POST /api/freeze {stage} — фиксация этапа (6-7 расширены в 7b-3); POST /api/build-manifest — сборка MANIFEST; GET /api/verify-release — проверка R1-R8; GET /api/release-files — список out/release/.

## 6. Формат хранения стен (явно)
- JSON — источник правды (walls_vN.json).
- SVG — просмотр, цвет по толщине, <title> с id.
- PNG — только фон, opacity 0.35, и он НЕ является результатом.
- Как посмотреть все «спасённые» стены: SVG в браузере / JSON в Excel-jq / приложение / diff v0↔vN.

## 7. DoD по шагам

| Шаг | Артефакт | Гейт | Ключевое условие |
|-----|----------|------|------------------|
| 0 | лог запуска | нет | запуск без ошибок |
| 1 | walls_vN.json, walls_vN.svg, page.png | нет | JSON — источник правды, растр только фон |
| 2 | размеры помещений | нет | размеры вычислены (опционально) |
| 3 | проёмы (opening) | нет | passage=true не закрыт мостиком; openings ~209-211 (было 211 в исходном прогоне, ±1%) |
| 4 | комнаты (room) | нет | у каждой комнаты id, contours, type |
| 5 | типы комнат (селект) | нет | тип из списка, а не «верно/неверно» |
| 6 | decisions.jsonl, LOCK | нет флагов priority≤2 без решения; deferred ≤5% | журнал целостен, повторный прогон — тот же хеш |
| 7 | MANIFEST, экспорт | --force требует comment ≥20 символов | MANIFEST подписан, все LOCK хешированы |

### Known Limitations (TASK 7a-fix completed; TASK 8a + 7c synced)
- verified=0 (без ручной верификации UX).
- Коридоры=2 (граф смежности сработал, adjacency rule in s8_classify).
- Шахты/вентканалы=0: vent pseudo-rooms V001–V174 убраны из s7_contours; классификация «Вентканал/Шахта» удалена из s8_classify (overcount 174 vs ~22 rooms, TASK 8).
- vents: 174 pairs (kind=vent, 360mm); 0/19 enclosed (4 walls), 10/19 with 1 wall → pairs-подход НЕ находит каналы. Настоящий канал = замкнутая 360mm-коробка (4 стены). Нужен контурный алгоритм (TASK 8d) или human-in-loop (TASK 8c). Диагностика: analysis/VENTS_ANALYSIS.md.
- Лестница: split на 2 части (было 58.76 м², стало 53.03 / 5.73 м² — s7_contours split); тип по aspect: > 3 → Коридор, < 2 → Лестница, иначе «не определён» (5.73 м² → Лестница, т.к. aspect<2).
- test_rebuild_endpoint возвращён в TASK 7c (был deferred в 7b-3 из-за tmp_path изоляции; теперь на реальных out/ backup+restore, tests/test_app.py). E2E suite: decision→undo→verify, freeze→LOCK, manifest→release (tests/test_e2e.py, TASK 7c).
- v2.0.0 — release candidate (TASK 7c): 48 passed (45 + test_rebuild + 2 E2E), 10 тегов до v1.5 + v2.0.0 = 11 тегов, verify_journal V1-V6 + verify_release R1-R8 PASS.
- Cross-floor robustness (TASK 9, page_006, 3-9 этажей, корпус 1, оси 33-31): пайплайн работает на другом этаже того же корпуса — ДА; параметры те же (mm_per_pt=35.2, plan_area_pt=[535,240,2145,730], формат 2526×1191 pt); метрики vs page_004 в пределах Δ≤2 (walls 1269/1271, flags 576/580, openings 210/209, final 74/76); forced freeze без ручных решений (run_all 1-7 без freeze падает на этапе 6 — нет walls_v1.0.json); vents 174 pairs на обоих листах (TASK 8d/8c). Диагностика: analysis/CROSS_FLOOR_REPORT.md.
- Cross-corpus robustness (TASK 9b + 9b-fix, page_020, 2-й этаж, оси А-Б, Литер 2, корпус 2; A2 1684×1191 pt): пайплайн работает на другом корпусе — ДА end-to-end без изменений кода (только config); mm_per_pt=35.2 (wall-gap подтверждён), page_width_pt=1684; v2.4.0 baseline: walls=838, final=40 (plan_area_pt=[280, 217, 1275, 707], по чертёжным аналогам v1); v2.4.1 fix: plan_area_pt=[233, 91, 1274, 761] (bbox без штампа +20pt) → walls=863 (+25), final=43 (+3: Прихожая+3, Коридор+1, Гном−1); rooms 7,8 НЕ обрезаны (было — обрезаны в v2.4.0, bbox top=185); walls_v0.svg: 863 rect, 6 цветов, 0 стен в штампе; Δ(004→020) v2.4.1: walls −32% (863/1271), final −43% (43/76) — пропорционально плану (995×490 pt против 1610×490 pt, 62%); run_all 1-10 с auto-freeze (TASK 10); Лестница R017 (13.75 м², плотность 0.65, aspect 4.30, split=0). НЕ held-out (held-out = другой проект/фирма): NOT tested. Диагностика: analysis/CROSS_CORPUS_REPORT.md (§Fix v2.4.1).
- s8 Лестница classifier (TASK 11): принцип — `4 in marks AND area>=8 AND openings/area>=0.3 AND aspect>=1.5` (плотность+геометрия, не счёт openings: R036r density 0.47/0.46 и aspect 2.29 на page_004/page_006 — стабильно; R059 density 0.12 — полоса, не клетка). Split-части: уверенный s8-тип главнее s7 aspect-типа (раньше s7 pixel-aspect флипал R036r в «не определён» на page_006); группа split_from наследует Лестница от любой части (фрагмент 5.73 м²). Cross-floor: R036r/R036l = Лестница на обоих листах; R059 ≠ Лестница. Регрессия page_004: распределение типов неизменено (76 комнат). Регрессионный тест: tests/test_s8_stability.py (TASK 9b, 3 теста: page_004 R036r/R036l, принцип density/aspect в коде, page_006 R036r/R059).
- Vents (TASK 8d-3): 16/18 санузлов с вентом (grid detection, Option A: 1 grid = 1 вентблок). R024, R043 — s8 misclassified (TASK 14). 9 medium matched (3 коридор + 6 прихожая), из них 3 уже в rooms_final как Вентканал и G-01 — exception → лист Excel «Medium (Type B, проверить)» = 5 новых (TASK 8d-3-fix, дедупликация), проверить. G-01 (3V×6H clusters, 10 intersections) — exception, отдельный лист «Exception (G-01, проверить)», проверить вручную (mix размеров). Total: 16 блоков «Вентканал» (src=vent_grid) в rooms_final (73% эталона 22); rooms_final = 92 (76+16); Excel «Шахты и вентканалы» = 16.
- Фасадные стены (TASK 17): `type="фасад"`, `src_type="manual_review"` на 72 стенах out/walls_v1.0.json (из c3-кандидатов 77: H 63/63 = 100%, V 9/14 = 64%); остальные 1196 стен — `type=null` (ключи отсутствовали → добавлены null, геометрия id/orient/c/mm/a/b/kind/src неизменна, deep-equal vs backup). 5 не-фасад (V0079, V0263, V0265, V0298, V0695 — все V) → `input/reviews/pool_for_task18.json`, пул TASK 18 (монолит). rooms_final=92 (76+16 Вентканал; TASK 17-fix — run_all 1–10 re-run, sha dcbf2849…) и vents_features=174 (восстановлен из backup out/, run_all не генерирует); verify_journal V3/V6 обновлён — label-ключи type/src_type вне output_hash и semantic diff (decisions-apply по id/mm/геометрии). Диагностика: analysis/17_fasad_label.md; скрипт scripts/17_fasad_label.py.

## 8. Открытые вопросы ко мне
1. Этап 2 (размеры) — включить в основной поток или оставить опциональным просмотром? Варианты: в основной поток / опционально.
2. Экспорт DXF — реализовывать сейчас или отложить на later? Варианты: сейчас / later.
3. Пользователь — один или несколько? Варианты: один / несколько.

## 9. Changelog
### [1.1] — 2026-12-06
- M1–M4: regions.npy перенесён только на этап 4 (flood-fill); s10_export — только на этап 7; s3_flags убран из этапа 0; s8b_type_review добавлен в этап 5; s11_validate добавлен в этап 7; таблица этапов выровнена с run_all.STEPS.
- M8, M10: gating и LOCK diff integer приведены к коду (s4_apply.py).
- m1–m5: детали этапов 0, 1, 3, 4, 5 скорректированы (входы/выходы).
- SPEC версия 1.0 → 1.1.

### [1.0] — исходная версия
- Первичная спецификация модели данных (wall, flag, decision, opening, room, LOCK, MANIFEST, RUN, state, config), таблица этапов 0–7, DoD.
