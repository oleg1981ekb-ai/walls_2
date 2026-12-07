"""Этап 4-5. Применение решений по стенам и фиксация модели v1.0.
Решения берутся из out/stage_1/decisions.jsonl (приоритет, append-only),
из walls_review_decisions.json (legacy, конвертируется на лету) и из wall_decisions.yaml
(ручные правки). Все правки пишутся в журнал.
Фиксация v1.0 запрещена, пока есть флаги высокого приоритета без решения (флаг --force отменяет запрет)."""
import hashlib
import json
import os
from datetime import UTC, datetime

import yaml

from walls_2.common import ROOT, cfg, jload, journal, jsave
from walls_2.s1_walls import write_svg

STAGE_1_DIR = ROOT / "out" / "stage_1"
DECISIONS_PATH = STAGE_1_DIR / "decisions.jsonl"
LEGACY_DECISIONS_PATH = ROOT / "walls_review_decisions.json"
MANUAL_PATH = ROOT / "wall_decisions.yaml"

ACTIONS_NOT_WALL = "not_wall"
ACTIONS_ADD_WALL = "add_wall"
ACTIONS_THICKNESS = "thickness"
ACTIONS_KEEP = "keep"
ACTIONS_DEFER = "defer"

ACTION_ALIASES = {
    "стена верна": ACTIONS_KEEP,
    "это не стена": ACTIONS_NOT_WALL,
    "нужно добавить стену": ACTIONS_ADD_WALL,
    "изменить толщину": ACTIONS_THICKNESS,
}

HIGH_PRIORITY = (1, 2)
DEFER_THRESHOLD = 0.05
FORCE_MIN_COMMENT = 20


def _journal(event, **kw):
    """Журнал событий этапа 1 — в events.jsonl, чтобы не загрязнять decisions.jsonl (SPEC §2.2)."""
    kw.pop("stage", None)
    journal(event, stage=1, is_decision=False, **kw)


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _canonical_json(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


def _sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_obj(obj):
    return _sha256_text(_canonical_json(obj))


def _load_legacy_decisions():
    """Читает walls_review_decisions.json (legacy). Возвращает список записей decisions.jsonl."""
    if not LEGACY_DECISIONS_PATH.exists():
        return []
    with open(LEGACY_DECISIONS_PATH, encoding="utf-8") as f:
        raw = json.load(f)
    if not raw:
        return []
    flags = jload("flags.json")
    records = []
    now = datetime.now(UTC).isoformat()
    for flag_id, action in raw.items():
        action = ACTION_ALIASES.get(action, action)
        wall_ids = []
        # Ищем флаг в загруженных, чтобы взять wall_ids
        flag_entry = next((f for f in flags if f["id"] == flag_id), None)
        if flag_entry and flag_entry.get("wall_ids"):
            wall_ids = flag_entry["wall_ids"]
        records.append({
            "schema": 1,
            "ts": now,
            "stage": 1,
            "user": "legacy_import",
            "subject": {"kind": "flag", "id": flag_id, "wall_ids": wall_ids},
            "action": action,
            "payload": {"remove": wall_ids} if action == ACTIONS_NOT_WALL else {},
            "prev": None,
            "session": "legacy_import",
        })
    return records


def _load_manual_decisions():
    """Читает wall_decisions.yaml (ручные правки). Возвращает список записей decisions.jsonl."""
    if not MANUAL_PATH.exists():
        return []
    with open(MANUAL_PATH, encoding="utf-8") as f:
        manual = yaml.safe_load(f) or {}
    records = []
    now = datetime.now(UTC).isoformat()

    for wid in manual.get("remove", []) or []:
        records.append({
            "schema": 1,
            "ts": now,
            "stage": 1,
            "user": "manual",
            "subject": {"kind": "wall", "id": wid, "wall_ids": [wid]},
            "action": ACTIONS_NOT_WALL,
            "payload": {"remove": [wid]},
            "prev": None,
            "session": "manual",
        })
    for wid, mm in (manual.get("thickness") or {}).items():
        records.append({
            "schema": 1,
            "ts": now,
            "stage": 1,
            "user": "manual",
            "subject": {"kind": "wall", "id": wid, "wall_ids": [wid]},
            "action": ACTIONS_THICKNESS,
            "payload": {"id": wid, "mm": mm},
            "prev": None,
            "session": "manual",
        })
    for n, w in enumerate(manual.get("add", []) or [], 1):
        records.append({
            "schema": 1,
            "ts": now,
            "stage": 1,
            "user": "manual",
            "subject": {"kind": "wall", "id": f"M{n:04d}", "wall_ids": [f"M{n:04d}"]},
            "action": ACTIONS_ADD_WALL,
            "payload": {"add": w},
            "prev": None,
            "session": "manual",
        })
    return records


def _load_stage1_decisions():
    """Читает существующие решения из out/stage_1/decisions.jsonl."""
    if not DECISIONS_PATH.exists():
        return []
    records = []
    with open(DECISIONS_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rec = json.loads(line)
                # Оставляем только записи-решения (имеют action + subject)
                if "action" in rec and "subject" in rec:
                    records.append(rec)
    return records


def _compute_prev_chain(records):
    """Добавляет prev к каждой записи (цепочка sha256)."""
    prev = None
    for rec in records:
        rec["prev"] = prev
        rec_text = _canonical_json(rec)
        prev = _sha256_text(rec_text)
    return records


def _append_decisions(new_records):
    """Добавляет новые решения в out/stage_1/decisions.jsonl."""
    STAGE_1_DIR.mkdir(parents=True, exist_ok=True)
    with open(DECISIONS_PATH, "a", encoding="utf-8") as f:
        f.writelines(_canonical_json(rec) + "\n" for rec in new_records)


def _create_lock(stage, input_bytes, output_obj, config_obj, decisions_count,
                 deferred_count=0, force=False, comment=""):
    """Общий helper для построения LOCK произвольного этапа.
    input_hash = sha256 сырых входных байт; output_hash = sha256 канонического JSON;
    diff считается по составу id, если output_obj — список словарей с 'id'."""
    input_hash = _sha256_text(input_bytes.decode("utf-8", errors="replace"))
    output_hash = _sha256_obj(output_obj)
    config_hash = _sha256_obj(config_obj)
    before = len(output_obj) if isinstance(output_obj, list) else 0
    return {
        "stage": stage,
        "frozen_at": datetime.now(UTC).isoformat(),
        "user": os.environ.get("USER", "system"),
        "input_hash": input_hash,
        "output_hash": output_hash,
        "config_hash": config_hash,
        "decisions_count": decisions_count,
        "deferred_count": deferred_count,
        "diff": {
            "before": before,
            "after": before,
            "removed": 0,
            "added": 0,
            "changed": 0,
        },
        "forced": bool(force),
        "comment": comment or "",
    }


def apply_decisions(walls, decisions, session="cli"):
    """Применяет решения к модели стен. Возвращает (new_walls, stats).
    stats: {removed, added, changed, deferred, decisions_count, open_flags, open_flag_ids}"""
    removed_ids = []
    added_walls = []
    changed_walls = []
    deferred_count = 0
    decisions_applied = 0

    {w["id"] for w in walls}
    max_manual_num = 0
    for w in walls:
        try:
            import re
            digits = re.sub(r"^[A-Z]+", "", w["id"])
            n = int(digits)
            max_manual_num = max(max_manual_num, n)
        except ValueError:
            pass

    for rec in decisions:
        action = rec["action"]
        payload = rec.get("payload", {})
        subject = rec.get("subject", {})
        subject.get("wall_ids", [])
        decisions_applied += 1

        if action == ACTIONS_NOT_WALL:
            for wid in payload.get("remove", []):
                before = len(walls)
                walls = [w for w in walls if w["id"] != wid]
                if len(walls) < before:
                    removed_ids.append(wid)
                    _journal("wall_removed", wall=wid, session=session, stage=1)
        elif action == ACTIONS_ADD_WALL:
            add_wall = dict(payload.get("add") or {})
            wid = add_wall.pop("id", None) or f"M{max_manual_num + len(added_walls) + 1:04d}"
            max_manual_num += 1
            wall_entry = dict(id=wid, kind="wall", src="manual", **add_wall)
            walls.append(wall_entry)
            added_walls.append(wid)
            _journal("wall_added", wall=wid, stage=1, session=session, **add_wall)
        elif action == ACTIONS_THICKNESS:
            wid = payload.get("id")
            mm = payload.get("mm")
            for w in walls:
                if w["id"] == wid:
                    old_mm = w["mm"]
                    w["mm"] = mm
                    changed_walls.append((wid, old_mm, mm))
                    _journal("wall_thickness", wall=wid, mm=mm, session=session, stage=1)
                    break
        elif action == ACTIONS_KEEP:
            pass  # без изменений
        elif action == ACTIONS_DEFER:
            deferred_count += 1
            _journal("wall_defer", flag=subject.get("id"), session=session, stage=1)

    stats = {
        "removed": len(removed_ids),
        "added": len(added_walls),
        "changed": len(changed_walls),
        "deferred": deferred_count,
        "decisions_count": decisions_applied,
        "removed_ids": removed_ids,
        "added_ids": added_walls,
    }
    return walls, stats


def run(freeze=False, force=False, comment=None):
    STAGE_1_DIR.mkdir(parents=True, exist_ok=True)

    # Загружаем стены (модель) и флаги
    walls = list(jload("walls_v0.json"))
    flags = jload("flags.json")
    {f["id"]: f for f in flags}

    # Загружаем решения с приоритетом: stage_1 jsonl (уже применены) > legacy > manual
    stage1_decisions = _load_stage1_decisions()
    legacy_decisions = _load_legacy_decisions()
    manual_decisions = _load_manual_decisions()

    # Объединяем ТОЛЬКО новые решения (legacy + manual) для применения
    stage1_flag_ids = {rec.get("subject", {}).get("id") for rec in stage1_decisions}
    new_legacy = [r for r in legacy_decisions if r.get("subject", {}).get("id") not in stage1_flag_ids]
    if new_legacy:
        _journal("legacy_decisions_loaded", count=len(new_legacy), session="cli", stage=1)
    new_decisions = new_legacy + manual_decisions

    # Применяем ТОЛЬКО новые решения к модели
    walls, stats = apply_decisions(walls, new_decisions, session="cli")

    # Сохраняем стены current
    jsave("walls_current.json", walls)
    write_svg(walls, "walls_current.svg")

    # Подсчитываем открытые флаги высокого приоритета (есть ли решения по ним)
    flag_ids_with_decision = set()
    for rec in stage1_decisions + new_decisions:
        subject_id = rec.get("subject", {}).get("id")
        if subject_id:
            flag_ids_with_decision.add(subject_id)

    open_flags = [
        f["id"] for f in flags
        if f.get("priority", 999) in HIGH_PRIORITY and f["id"] not in flag_ids_with_decision
    ]

    total_flags = len([f for f in flags if f.get("priority", 999) in HIGH_PRIORITY])
    deferred_ratio = (stats["deferred"] / total_flags) if total_flags else 0.0

    # Гейт фиксации
    if freeze:
        if not force:
            if open_flags:
                print("Фиксация v1.0 отклонена: есть флаги высокого приоритета без решения.")
                for fid in open_flags:
                    print(f"  {fid}")
                return False
            if deferred_ratio > DEFER_THRESHOLD:
                print(f"Фиксация v1.0 отклонена: доля отложенных решений {deferred_ratio:.2%} > 5%.")
                return False

        if force and (not comment or len(comment.strip()) < FORCE_MIN_COMMENT):
            print(f"Фиксация v1.0 с --force требует comment не менее {FORCE_MIN_COMMENT} символов.")
            return False

    # Записываем новые решения в stage_1/decisions.jsonl с цепочкой prev
    new_records = []
    now = datetime.now(UTC).isoformat()

    # Добавляем решения из legacy и manual (stage1 уже записаны)
    for rec in legacy_decisions + manual_decisions:
        new_records.append({
            "schema": 1,
            "ts": now,
            "stage": 1,
            "user": rec.get("user", "cli"),
            "subject": rec.get("subject", {"kind": "flag", "id": "", "wall_ids": []}),
            "action": rec["action"],
            "payload": rec.get("payload", {}),
            "prev": None,
            "session": rec.get("session", "cli"),
        })

    # Добавляем решения из wall_decisions.yaml (ручные правки) — уже в manual_decisions
    # (все уже покрыто выше)

    if new_records:
        _compute_prev_chain(new_records)
        _append_decisions(new_records)

    for rec in stage1_decisions + new_decisions:
        _journal("flag_decision",
                flag=rec.get("subject", {}).get("id", ""),
                action=rec["action"],
                session=rec.get("session", "cli"),
                stage=1)

    # Фиксация v1.0
    if freeze:
        out_walls = list(walls)
        jsave("walls_v1.0.json", out_walls)
        write_svg(out_walls, "walls_v1.0.svg")

        # Строим LOCK
        v0_bytes = (ROOT / "out" / "walls_v0.json").read_bytes()
        flags_bytes = (ROOT / "out" / "flags.json").read_bytes()
        input_hash = _sha256_text((v0_bytes + flags_bytes).decode("utf-8", errors="replace"))

        output_hash = _sha256_obj(out_walls)
        config_hash = _sha256_obj(cfg())

        # Вычисляем diff
        before_ids = {w["id"] for w in jload("walls_v0.json")}
        after_ids = {w["id"] for w in out_walls}
        removed = list(before_ids - after_ids)
        added = list(after_ids - before_ids)
        changed = stats["changed"]

        lock = {
            "stage": 1,
            "frozen_at": now,
            "user": os.environ.get("USER", "system"),
            "input_hash": input_hash,
            "output_hash": output_hash,
            "config_hash": config_hash,
            "decisions_count": stats["decisions_count"],
            "deferred_count": stats["deferred"],
            "diff": {
                "before": len(jload("walls_v0.json")),
                "after": len(out_walls),
                "removed": len(removed),
                "added": len(added),
                "changed": changed,
            },
            "forced": bool(force),
            "comment": comment or "",
        }
        with open(STAGE_1_DIR / "LOCK", "w", encoding="utf-8") as f:
            json.dump(lock, f, ensure_ascii=False, indent=1)
        _journal("walls_frozen", version="1.0", count=len(out_walls),
                forced=bool(force), comment=lock["comment"], session="cli", stage=1)
        print("Модель стен v1.0 зафиксирована: out/stage_1/walls_v1.0.json + LOCK")
    else:
        # Сохраняем обновлённые стены тоже как v0 (для продолжения)
        jsave("walls_v0.json", walls)

    len(flags)
    print(f"Этап 4: стен {len(walls)}, решений {stats['decisions_count']}, "
          f"открытых флагов высокого приоритета {len(open_flags)}, "
          f"отложено {stats['deferred']}")
    return True


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--comment", default="")
    args = parser.parse_args()
    run(freeze=args.freeze, force=args.force, comment=args.comment)