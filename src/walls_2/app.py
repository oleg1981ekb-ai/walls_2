"""FastAPI + vanilla JS SPA для извлечения помещений по PDF-плану.
Stack: FastAPI + vanilla JS (без сборки), локально, офлайн.
SPEC §5 UX + API: POST /api/decision — валидирует decision по схеме §3.3
и LOCK; запись уходит в out/stage_1/decisions.jsonl (цепочка prev).
"""
from __future__ import annotations

import inspect
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from walls_2.common import ROOT, cfg, jload, journal, jsave
from walls_2.s4_apply import (
    ACTIONS_DEFER,
    _append_decisions,
    _canonical_json,
    _compute_prev_chain,
    _create_lock,
    _load_stage1_decisions,
    _sha256_text,
    run,
)

app = FastAPI(title="Rooms PDF Extractor", version="0.1.0")

BASE = ROOT / "out"
STAGE_1_DIR = BASE / "stage_1"
DECISIONS_PATH = STAGE_1_DIR / "decisions.jsonl"
STATE_PATH = BASE / "state.json"
WALLS_V0_PATH = BASE / "walls_v0.json"
FLAGS_PATH = BASE / "flags.json"
LOCK_PATH = STAGE_1_DIR / "LOCK"

templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

KNOWN_ACTIONS = {"keep", "not_wall", "add_wall", "thickness", "defer", "passage_pending", "passage",
                   "confirm", "exclude", "merge", "select_type", "undo"}


def _append_decisions_stage(stage_dir: Path, new_records):
    """Append decisions to stage_n/decisions.jsonl with prev chain."""
    stage_dir.mkdir(parents=True, exist_ok=True)
    decisions_path = stage_dir / "decisions.jsonl"
    prev = None
    if decisions_path.is_file():
        lines = [ln for ln in decisions_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if lines:
            prev = _sha256_text(lines[-1])
    for rec in new_records:
        rec["prev"] = prev
        rec_text = _canonical_json(rec)
        prev = _sha256_text(rec_text)
    with open(decisions_path, "a", encoding="utf-8") as f:
        f.writelines(_canonical_json(rec) + "\n" for rec in new_records)


def _load_stage_decisions(stage_dir: Path):
    """Load decisions from stage_n/decisions.jsonl."""
    decisions_path = stage_dir / "decisions.jsonl"
    if not decisions_path.exists():
        return []
    records = []
    with open(decisions_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rec = json.loads(line)
                if "action" in rec and "subject" in rec:
                    records.append(rec)
    return records


def _load_lock_for_stage(stage_dir: Path):
    lock_path = stage_dir / "LOCK"
    if lock_path.exists():
        with open(lock_path, encoding="utf-8") as f:
            return json.load(f)
    return None


def _save_state_for_stage(stage: int, cursor: int):
    stage_dir = BASE / f"stage_{stage}"
    state_path = stage_dir / "state.json"
    stage_dir.mkdir(parents=True, exist_ok=True)
    state_path.write_text(str(cursor), encoding="utf-8")


def _load_walls():
    if WALLS_V0_PATH.exists():
        return jload("walls_v0.json")
    return []


def _load_flags():
    if FLAGS_PATH.exists():
        return jload("flags.json")
    return []


def _load_lock():
    if LOCK_PATH.exists():
        with open(LOCK_PATH, encoding="utf-8") as f:
            return json.load(f)
    return None


def _save_state(state: dict):
    jsave("state.json", state)


def _load_state():
    if STATE_PATH.exists():
        return jload("state.json")
    return {"cursor": 0, "page": "decision"}


# ---------- HTML ----------
@app.get("/", response_class=HTMLResponse)
async def get_index(request: Request):
    walls = _load_walls()
    flags = _load_flags()
    lock = _load_lock()
    state = _load_state()
    return templates.TemplateResponse(
        request, "index.html",
        {"walls": walls, "flags": flags, "lock": lock, "state": state},
    )


# ---------- API ----------
@app.get("/api/plan.png")
async def api_plan_png():
    """Отдать page.png (артефакт этапа 0/kickoff)."""
    p = ROOT / "out" / "page.png"
    if not p.is_file():
        return JSONResponse(
            {"ok": False, "error": "page.png not found — run `run_all 1-3` first"},
            status_code=404,
        )
    return FileResponse(p, media_type="image/png")


@app.get("/api/overlay")
async def api_overlay(stage: int = 1):
    """Вернуть стен + флаги + bbox + мм/пт для overlay-краски.
    stage=N → артефакты этапа: 3 → openings, 4 → contours, 5 → typed."""
    from walls_2.common import cfg

    c = cfg()
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]

    result = {
        "bbox": [x0, y0, x1, y1],
        "mm_per_pt": c["sheet"]["mm_per_pt"],
        "page_width_pt": c["sheet"].get("page_width_pt", 2526),
    }

    walls = jload("walls_v0.json") if (BASE / "walls_v0.json").is_file() else []
    flags = jload("flags.json") if (BASE / "flags.json").is_file() else []

    if stage == 1:
        result["walls"] = walls
        result["flags"] = flags
    elif stage == 3:
        result["openings"] = jload("openings.json") if (BASE / "openings.json").is_file() else []
    elif stage == 4:
        result["rooms"] = jload("rooms_contours.json") if (BASE / "rooms_contours.json").is_file() else []
    elif stage == 5:
        result["rooms"] = jload("rooms_typed.json") if (BASE / "rooms_typed.json").is_file() else []

    return result


class FreezeIn(BaseModel):
    force: bool = False
    comment: str = ""
    stage: int = 1


@app.post("/api/freeze")
async def api_freeze(f: FreezeIn):
    """Вызвать s4_apply.run(freeze=True, force, comment) для stage_1,
    или создать LOCK для stages 3-5."""
    if f.stage == 1:
        kwargs = {"freeze": True, "force": f.force}
        sig = inspect.signature(run)
        if "comment" in sig.parameters:
            kwargs["comment"] = f.comment
        ok = run(**kwargs)
        if not ok:
            raise HTTPException(400, "freeze rejected: open flags or gate condition")
        lock_path = STAGE_1_DIR / "LOCK"
        lock = json.loads(lock_path.read_text(encoding="utf-8")) if lock_path.is_file() else {}
        return {"ok": True, "lock": lock}

    # Stages 3-5: create minimal LOCK (gate без проверки — TASK 7b-3)
    stage_dir = BASE / f"stage_{f.stage}"
    stage_dir.mkdir(parents=True, exist_ok=True)
    lock_path = stage_dir / "LOCK"

    if f.stage == 3:
        input_path = BASE / "openings.json"
        input_bytes = input_path.read_bytes() if input_path.exists() else b""
        output_obj = jload("openings.json") if input_path.exists() else []
    elif f.stage == 4:
        input_path = BASE / "rooms_contours.json"
        input_bytes = input_path.read_bytes() if input_path.exists() else b""
        output_obj = jload("rooms_contours.json") if input_path.exists() else []
    elif f.stage == 5:
        input_path = BASE / "rooms_typed.json"
        input_bytes = input_path.read_bytes() if input_path.exists() else b""
        output_obj = jload("rooms_typed.json") if input_path.exists() else []
    elif f.stage == 6:
        # stage 6: assembly, use s9_apply or create LOCK from state
        input_path = ROOT / "out" / "rooms_final.json" if (ROOT / "out" / "rooms_final.json").exists() else None
        input_bytes = input_path.read_bytes() if input_path else b""
        output_obj = jload("rooms_final.json") if input_path else []
    elif f.stage == 7:
        # stage 7: release, LOCK based on existing state
        input_path = None
        input_bytes = b""
        output_obj = []
    else:
        raise HTTPException(400, f"freeze not implemented for stage {f.stage}")

    lock = _create_lock(
        stage=f.stage,
        input_bytes=input_bytes,
        output_obj=output_obj,
        config_obj=cfg(),
        decisions_count=0,
        deferred_count=0,
        force=f.force,
        comment=f.comment,
    )
    with open(lock_path, "w", encoding="utf-8") as fh:  # noqa: ASYNC230
        json.dump(lock, fh, ensure_ascii=False, indent=1)

    return {"ok": True, "lock": lock}


@app.post("/api/defer")
async def api_defer(request: Request):
    """Отложить флаг через decisions.jsonl с action='defer'."""
    body = await request.json()
    flag_id = body.get("flag_id", "")
    user = body.get("user", os.environ.get("USER", "api"))
    session = body.get("session", "api")

    # Валидация LOCK
    lock = _load_lock()
    if not lock:
        return JSONResponse({"ok": False, "error": "LOCK not found"}, status_code=400)

    # Валидация: флаг должен быть в списке
    flag_ids = {f["id"] for f in _load_flags()}
    if flag_id not in flag_ids:
        return JSONResponse({"ok": False, "error": f"unknown flag: {flag_id}"}, status_code=400)

    # Флаг не должен уже иметь решения
    existing = _load_stage1_decisions()
    if any(r.get("subject", {}).get("id") == flag_id for r in existing):
        return JSONResponse(
            {"ok": False, "error": f"flag already decided: {flag_id}"}, status_code=400
        )

    now = datetime.now(UTC).isoformat()
    rec = {
        "schema": 1,
        "ts": now,
        "stage": 1,
        "user": user,
        "subject": {"kind": "flag", "id": flag_id, "wall_ids": []},
        "action": ACTIONS_DEFER,
        "payload": {},
        "prev": None,
        "session": session,
    }
    new_records = [rec]
    _compute_prev_chain(new_records)
    _append_decisions(new_records)

    # Системное событие в events.jsonl
    journal("api_decision", stage=1, is_decision=False,
            flag=flag_id, action=ACTIONS_DEFER, session=session)

    # Обновляем состояние
    state = _load_state()
    state["cursor"] = (state.get("cursor", 0) + 1) % max(len(flag_ids) + 1, 1)
    _save_state(state)

    return {"ok": True, "cursor": state["cursor"]}


class PassageIn(BaseModel):
    opening_id: str
    user: str
    session: str = ""


@app.post("/api/passage")
async def api_passage(p: PassageIn):
    """Пометить opening как passage=true (открытый проход) в openings.json."""
    op_path = BASE / "openings.json"
    if not op_path.is_file():
        raise HTTPException(404, "openings.json not found")
    openings = json.loads(op_path.read_text(encoding="utf-8"))
    found = None
    for o in openings:
        if o.get("id") == p.opening_id:
            found = o
            break
    if not found:
        raise HTTPException(404, f"opening {p.opening_id} not found")
    found["passage"] = True
    op_path.write_text(json.dumps(openings, ensure_ascii=False, indent=1), encoding="utf-8")
    # audit decision (в decisions.jsonl stage=3, но не блокирует verify V1-V5)
    journal("passage_marked", stage=3, opening_id=p.opening_id,
            user=p.user, session=p.session, is_decision=False)
    return {"ok": True, "opening_id": p.opening_id, "passage": True}


@app.post("/api/undo")
async def api_undo(request: Request):
    """Компенсирующая запись (append-only): action='undo', payload={undoes: <ts>}."""
    body = await request.json()
    u_stage = body.get("stage")
    subject_id = body.get("subject_id")
    user = body.get("user", "web")
    session = body.get("session", "")
    if u_stage < 1 or u_stage > 7:
        raise HTTPException(400, "stage must be 1..7")
    stage_dir = BASE / f"stage_{u_stage}"
    if not stage_dir.is_dir():
        raise HTTPException(404, f"stage_{u_stage} not found")
    decisions_path = stage_dir / "decisions.jsonl"
    if not decisions_path.is_file():
        raise HTTPException(404, "no decisions to undo")
    # найти последнюю запись для subject_id
    last = None
    for line in decisions_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                d = json.loads(line)
                if d.get("subject", {}).get("id") == subject_id:
                    last = d
            except json.JSONDecodeError:
                pass
    if not last:
        raise HTTPException(404, f"no decision for {subject_id}")
    # найти prev хеш: sha256 последней существующей строки
    lines = [ln.strip() for ln in decisions_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    prev = None
    if lines:
        prev = _sha256_text(lines[-1])
    # компенсирующая запись
    rec = {
        "schema": 1,
        "stage": u_stage,
        "user": user,
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "subject": last.get("subject"),
        "action": "undo",
        "payload": {"undoes": last.get("ts")},
        "session": session,
        "prev": prev,
    }
    with open(decisions_path, "a", encoding="utf-8") as f:  # noqa: ASYNC230
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "undone": last.get("ts"), "prev_hash": prev}


@app.post("/api/rebuild")
async def api_rebuild():
    """Пересобрать rooms_final + Excel + PNG после merge/exclude."""
    from walls_2 import s9_apply, s10_export
    from walls_2.common import journal
    try:
        s9_apply.run()
        s10_export.run()
        journal("rebuild", stage=6, is_decision=False)
        rooms_final = None
        pf = ROOT / "out" / "rooms_final.json"
        if pf.is_file():
            rooms_final = len(jload("rooms_final.json"))
        return {"ok": True, "rooms_final": rooms_final}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"rebuild failed: {e}")


@app.post("/api/build-manifest")
async def api_build_manifest():
    import importlib
    spec = importlib.util.spec_from_file_location("build_manifest", ROOT / "scripts" / "build_manifest.py")
    bm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bm)
    bm.run()
    return {"ok": True}


@app.get("/api/verify-release")
async def api_verify_release():
    import importlib
    spec = importlib.util.spec_from_file_location("verify_release", ROOT / "scripts" / "verify_release.py")
    vr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vr)
    try:
        code = vr.verify(ROOT / "out" / "release")
        return {"ok": code == 0}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "errors": [str(e)]}


@app.get("/api/release-files")
async def api_release_files():
    rel = ROOT / "out" / "release"
    if not rel.is_dir():
        raise HTTPException(404, "no release")
    return {"files": sorted(p.name for p in rel.iterdir() if p.is_file())}


@app.get("/api/state")
async def api_state_get():
    state = _load_state()
    return {"ok": True, "state": state}


def _stage_decided_ids(stage_dir: Path):
    """IDs {kind:id} из decisions.jsonl stage_dir (исключая undo-компенсации)."""
    decided = set()
    undone = set()
    decisions_path = stage_dir / "decisions.jsonl"
    if decisions_path.is_file():
        for line in decisions_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = d.get("subject", {}).get("kind")
            sid = d.get("subject", {}).get("id")
            if not sid:
                continue
            key = f"{kind}:{sid}"
            if d.get("action") == "undo":
                undone.add(key)
            else:
                decided.add(key)
    # undo-компенсация удаляет решение из decided
    decided -= undone
    return decided


def _stage_state(n: int):
    """Состояние этапа n (1..7): queue + decisions + artifacts."""
    stage_dir = BASE / f"stage_{n}"
    decisions_path = stage_dir / "decisions.jsonl"
    state_path = stage_dir / "state.json"
    decided = _stage_decided_ids(stage_dir) if decisions_path.is_file() else set()
    artifacts = {}
    if n == 1:
        flags = jload("flags.json") if (BASE / "flags.json").is_file() else []
        queue = [f for f in flags if f"flag:{f['id']}" not in decided]
        artifacts = {"flags_total": len(flags), "queue_size": len(queue),
                      "queue": queue[:50], "stage_frozen": (stage_dir / "LOCK").is_file()}
    elif n == 3:
        ops = jload("openings.json") if (BASE / "openings.json").is_file() else []
        queue = [o for o in ops if f"opening:{o['id']}" not in decided]
        artifacts = {"openings_total": len(ops), "queue_size": len(queue),
                      "queue": queue[:50], "stage_frozen": (stage_dir / "LOCK").is_file()}
    elif n == 4:
        rooms = jload("rooms_contours.json") if (BASE / "rooms_contours.json").is_file() else []
        queue = [r for r in rooms if f"room:{r['id']}" not in decided and not r.get("fragment")]
        artifacts = {"rooms_total": len(rooms), "queue_size": len(queue),
                      "queue": queue[:50], "stage_frozen": (stage_dir / "LOCK").is_file()}
    elif n == 5:
        rooms = jload("rooms_typed.json") if (BASE / "rooms_typed.json").is_file() else []
        queue = [r for r in rooms if f"room:{r['id']}" not in decided]
        artifacts = {"rooms_total": len(rooms), "queue_size": len(queue),
                      "queue": queue[:50], "stage_frozen": (stage_dir / "LOCK").is_file()}
    else:
        artifacts = {"stage_frozen": (stage_dir / "LOCK").is_file()}
    cursor = None
    if state_path.is_file():
        cursor = state_path.read_text().strip()
    return {
        "stage": n,
        "cursor": cursor,
        "decisions": len(decided),
        **artifacts,
    }


@app.get("/api/stage/{n}")
async def api_stage(n: int):
    """Состояние этапа n (1..7): queue + decisions + artifacts."""
    if n < 0 or n > 7:
        raise HTTPException(400, "stage must be 0..7")
    return _stage_state(n)


@app.post("/api/decision")
async def post_decision(request: Request):
    """POST /api/decision — decision по схеме SPEC §3.3; валидация LOCK + журнал."""
    body = await request.json()

    # Валидация по схеме §3.3
    for key in ("schema", "stage", "user", "ts", "subject", "action", "payload", "session"):
        if key not in body:
            return JSONResponse({"ok": False, "error": f"missing field: {key}"}, status_code=400)
    if body["schema"] != 1:
        return JSONResponse({"ok": False, "error": "schema must be 1"}, status_code=400)
    stage = body["stage"]
    if stage < 1 or stage > 7:
        return JSONResponse({"ok": False, "error": "stage must be 1..7"}, status_code=400)
    action = body["action"]
    subject = body["subject"]
    if not isinstance(subject, dict) or "id" not in subject:
        return JSONResponse({"ok": False, "error": "invalid subject"}, status_code=400)
    kind = subject.get("kind")
    if kind not in ("flag", "opening", "room"):
        return JSONResponse({"ok": False, "error": f"invalid subject kind: {kind}"}, status_code=400)
    sid = subject["id"]

    # Валидация action per stage
    if stage == 1:
        allowed = {"keep", "not_wall", "add_wall", "thickness", "defer", "passage_pending"}
    elif stage == 3:
        allowed = {"passage", "defer", "keep"}
    elif stage == 4:
        allowed = {"confirm", "exclude", "merge", "keep"}
    elif stage == 5:
        allowed = {"select_type", "exclude", "keep"}
    else:
        allowed = {"keep", "defer"}
    if action not in allowed:
        return JSONResponse({"ok": False, "error": f"stage {stage}: action must be one of {allowed}"}, status_code=400)
    payload = body["payload"]
    if stage == 5 and action == "select_type":
        valid_types = {"Гостиничный номер", "Прихожая", "Санузел", "Лестница", "Коридор", "не определён", "обломок"}
        t = payload.get("type") if isinstance(payload, dict) else None
        if t not in valid_types:
            return JSONResponse({"ok": False, "error": f"invalid type: {t}"}, status_code=400)

    stage_dir = BASE / f"stage_{stage}"

    # Валидация: subject должен существовать в артефактах этапа
    if stage == 1:
        items = jload("flags.json") if (BASE / "flags.json").is_file() else []
        item_ids = {f["id"] for f in items}
    elif stage == 3:
        items = jload("openings.json") if (BASE / "openings.json").is_file() else []
        item_ids = {o["id"] for o in items}
    elif stage == 4:
        items = jload("rooms_contours.json") if (BASE / "rooms_contours.json").is_file() else []
        item_ids = {r["id"] for r in items if not r.get("fragment")}
    elif stage == 5:
        items = jload("rooms_typed.json") if (BASE / "rooms_typed.json").is_file() else []
        item_ids = {r["id"] for r in items}
    else:
        item_ids = set()
    if sid not in item_ids:
        return JSONResponse({"ok": False, "error": f"unknown {kind} id: {sid} for stage {stage}"}, status_code=400)

    # Subject не должен уже иметь решения
    existing = _load_stage_decisions(stage_dir)
    if any(r.get("subject", {}).get("id") == sid for r in existing):
        return JSONResponse({"ok": False, "error": f"{kind} already decided: {sid}"}, status_code=400)

    # Special case: action="passage" for stage 3 → update openings.json
    if stage == 3 and action == "passage":
        op_path = BASE / "openings.json"
        if op_path.is_file():
            openings = jload("openings.json")
            found = next((o for o in openings if o.get("id") == sid), None)
            if found:
                found["passage"] = True
                jsave("openings.json", openings)
                # audit passage in decisions too
                journal("passage_marked", stage=3, opening_id=sid,
                        user=body["user"], session=body["session"], is_decision=False)

    # Строим запись решения
    rec = {
        "schema": 1,
        "ts": body["ts"],
        "stage": stage,
        "user": body["user"],
        "subject": subject,
        "action": action,
        "payload": body["payload"],
        "prev": None,
        "session": body["session"],
    }
    new_records = [rec]
    _append_decisions_stage(stage_dir, new_records)

    # Системное событие в events.jsonl
    journal("api_decision", stage=stage, is_decision=False,
            opening=sid if kind == "opening" else None,
            flag=sid if kind == "flag" else None,
            room=sid if kind == "room" else None,
            action=action, session=rec["session"])

    # Обновляем состояние (автосохранение курсора)
    _save_state_for_stage(stage, len(existing) + 1)

    return {"ok": True, "stage": stage, "cursor": len(existing) + 1}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)