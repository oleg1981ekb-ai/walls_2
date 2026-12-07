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

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from walls_2.common import ROOT, jload, journal, jsave
from walls_2.s4_apply import (
    ACTIONS_DEFER,
    _append_decisions,
    _compute_prev_chain,
    _load_stage1_decisions,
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

KNOWN_ACTIONS = {"keep", "not_wall", "add_wall", "thickness", "defer", "passage_pending", "passage"}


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
async def api_overlay():
    """Вернуть стен + флаги + bbox + мм/пт для overlay-краски."""
    from walls_2.common import cfg

    c = cfg()
    x0, y0, x1, y1 = c["sheet"]["plan_area_pt"]
    walls = jload("walls_v0.json") if (ROOT / "out" / "walls_v0.json").is_file() else []
    flags = jload("flags.json") if (ROOT / "out" / "flags.json").is_file() else []

    return {
        "bbox": [x0, y0, x1, y1],
        "mm_per_pt": c["sheet"]["mm_per_pt"],
        "page_width_pt": c["sheet"].get("page_width_pt", 2526),
        "walls": walls,
        "flags": flags,
    }


class FreezeIn(BaseModel):
    force: bool = False
    comment: str = ""


@app.post("/api/freeze")
async def api_freeze(f: FreezeIn):
    """Вызвать s4_apply.run(freeze=True, force, comment)."""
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


@app.get("/api/state")
async def api_state_get():
    state = _load_state()
    return {"ok": True, "state": state}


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
    if body["action"] not in KNOWN_ACTIONS:
        return JSONResponse({"ok": False, "error": f"invalid action: {body['action']}"}, status_code=400)
    subject = body["subject"]
    if not isinstance(subject, dict) or "id" not in subject:
        return JSONResponse({"ok": False, "error": "invalid subject"}, status_code=400)

    # Валидация LOCK
    lock = _load_lock()
    if not lock:
        return JSONResponse({"ok": False, "error": "LOCK not found"}, status_code=400)

    # Флаг должен существовать в списке флагов
    flag_ids = {f["id"] for f in _load_flags()}
    if subject["id"] not in flag_ids:
        return JSONResponse({"ok": False, "error": f"unknown flag id: {subject['id']}"}, status_code=400)

    # Флаг не должен уже иметь решения (одно решение на флаг)
    existing = _load_stage1_decisions()
    if any(r.get("subject", {}).get("id") == subject["id"] for r in existing):
        return JSONResponse({"ok": False, "error": f"flag already decided: {subject['id']}"}, status_code=400)

    # Строим запись решения
    rec = {
        "schema": 1,
        "ts": body["ts"],
        "stage": 1,
        "user": body["user"],
        "subject": subject,
        "action": body["action"],
        "payload": body["payload"],
        "prev": None,
        "session": body["session"],
    }
    new_records = [rec]
    _compute_prev_chain(new_records)
    _append_decisions(new_records)

    # Системное событие в events.jsonl
    journal("api_decision", stage=1, is_decision=False,
            flag=subject["id"], action=rec["action"], session=rec["session"])

    # Обновляем состояние (автосохранение)
    state = _load_state()
    state["cursor"] = (state.get("cursor", 0) + 1) % max(len(flag_ids) + 1, 1)
    _save_state(state)

    return {"ok": True, "cursor": state["cursor"]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)