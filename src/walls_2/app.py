"""FastAPI + vanilla JS SPA для извлечения помещений по PDF-плану.
Stack: FastAPI + vanilla JS (без сборки), локально, офлайн.
SPEC §5 UX + API: POST /api/decision — валидирует decision по схеме §3.3
и LOCK; запись уходит в out/stage_1/decisions.jsonl (цепочка prev).
"""
from __future__ import annotations

import json

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from walls_2.common import ROOT, jload, journal, jsave
from walls_2.s4_apply import (
    _append_decisions,
    _compute_prev_chain,
    _load_stage1_decisions,
)

app = FastAPI(title="Rooms PDF Extractor", version="0.1.0")

BASE = ROOT / "out"
STAGE_1_DIR = BASE / "stage_1"
DECISIONS_PATH = STAGE_1_DIR / "decisions.jsonl"
STATE_PATH = BASE / "state.json"
WALLS_V0_PATH = ROOT / "walls_v0.json"
FLAGS_PATH = ROOT / "flags.json"
LOCK_PATH = STAGE_1_DIR / "LOCK"

templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

KNOWN_ACTIONS = {"keep", "not_wall", "add_wall", "thickness", "defer"}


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


def _sha256_text(text):
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------- HTML ----------
@app.get("/", response_class=HTMLResponse)
async def get_index(request: Request):
    walls = _load_walls()
    flags = _load_flags()
    lock = _load_lock()
    state = _load_state()
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "walls": walls, "flags": flags, "lock": lock, "state": state},
    )


# ---------- API ----------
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


@app.post("/api/next-flag")
async def next_flag():
    state = _load_state()
    flags = _load_flags()
    state["cursor"] = (state.get("cursor", 0) + 1) % max(len(flags), 1)
    _save_state(state)
    return {"ok": True, "cursor": state["cursor"], "total": len(flags)}


@app.post("/api/state")
async def post_state(request: Request):
    state = await request.json()
    _save_state(state)
    return {"ok": True, "state": state}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)