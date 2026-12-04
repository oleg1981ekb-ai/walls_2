# Workflow: /handoff

## Роль
Текущий контекст сессии сохраняется в `activeContext.md` (неверсионируемый, gitignored, не в agent-ignore.txt), а прогресс дописывается в `progress.md` (append-only, gitignored). Перед записью запускается freshness-gate.

## Шаг 0. Справка (`-h` / `--help`)
Если передан флаг `-h` или `--help` — выведи справку ниже и **остановись**, не запуская gate и не записывая файлы:

```
/handoff — сохранить текущий контекст сессии для последующего /resume.

Использование:
  /handoff
  /handoff -h | --help

Что делает:
  1. Запускает freshness-gate (python scripts/freshness_gate.py).
  2. Записывает activeContext.md (tree/memory fingerprints, model_id, stage, summary).
  3. Дописывает запись в append-only progress.md.

Опции:
  -h, --help   Показать эту справку и выйти.
```

## Порядок работы

1. **Вызов**: пользователь/агент запускает `/handoff` без аргументов.
2. **Freshness gate**: запустить `python scripts/freshness_gate.py`. Если exit code ≠ 0 — остановиться, не записывать состояние.
3. **activeContext.md**: записать текущий контекст:
   - `tree_fingerprint:` — отпечаток дерева (`HEAD` + `git diff HEAD`)
   - `memory_json_hash:` — content-hash `.kilo/memory.json`
   - `work_dir_hash:` — отпечаток `work/` (при наличии)
   - `model_id:` — точный ID текущей модели (например, `kilo/openrouter/free`)
   - `stage:` — текущий этап задачи
   - `summary:` — краткое описание состояния (до 200 слов)
4. **progress.md**: дописать запись (append-only):
   - ISO-8601 timestamp
   - `stage:`
   - `summary:`
   - `model_id:`
   - tree_fingerprint для связи с activeContext.md
5. **Подтверждение**: вывести, что состояние сохранено, и предложить `/resume` при возврате к задаче.

## Ограничения
- Не создавать `STATE.md`.
- Не изменять `.gitignore` или `agent-ignore.txt`.
- `activeContext.md` и `progress.md` — исключить из коммитов (gitignored).