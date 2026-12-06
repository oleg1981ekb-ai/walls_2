
from walls_2.s4_apply import (
    ACTIONS_ADD_WALL,
    ACTIONS_DEFER,
    ACTIONS_NOT_WALL,
    ACTIONS_THICKNESS,
    _canonical_json,
    _compute_prev_chain,
    _sha256_text,
    apply_decisions,
)


def _make_wall(wid, orient, c, mm, a, b):
    return {"id": wid, "kind": "wall", "orient": orient, "c": c, "mm": mm, "a": a, "b": b, "src": "auto"}


def test_not_wall_removes_wall():
    walls = [
        _make_wall("V0001", "v", 100.0, 120, 0.0, 50.0),
        _make_wall("V0002", "v", 150.0, 200, 10.0, 40.0),
        _make_wall("V0003", "v", 200.0, 100, 0.0, 60.0),
    ]
    decisions = [
        {
            "schema": 1, "ts": "2026-12-05T00:00:00", "stage": 1,
            "user": "test",
            "subject": {"kind": "flag", "id": "F0001", "wall_ids": ["V0002"]},
            "action": ACTIONS_NOT_WALL,
            "payload": {"remove": ["V0002"]},
            "prev": None, "session": "test",
        }
    ]
    new_walls, stats = apply_decisions(walls, decisions)
    assert len(new_walls) == 2
    assert "V0002" not in [w["id"] for w in new_walls]
    assert stats["removed"] == 1
    assert "V0002" in stats["removed_ids"]


def test_thickness_changes_mm():
    walls = [
        _make_wall("V0001", "v", 100.0, 120, 0.0, 50.0),
        _make_wall("V0002", "v", 150.0, 200, 10.0, 40.0),
    ]
    decisions = [
        {
            "schema": 1, "ts": "2026-12-05T00:00:00", "stage": 1,
            "user": "test",
            "subject": {"kind": "flag", "id": "F0001", "wall_ids": ["V0002"]},
            "action": ACTIONS_THICKNESS,
            "payload": {"id": "V0002", "mm": 250},
            "prev": None, "session": "test",
        }
    ]
    new_walls, stats = apply_decisions(walls, decisions)
    v2 = next(w for w in new_walls if w["id"] == "V0002")
    assert v2["mm"] == 250
    assert stats["changed"] == 1


def test_add_wall():
    walls = [_make_wall("V0001", "v", 100.0, 120, 0.0, 50.0)]
    decisions = [
        {
            "schema": 1, "ts": "2026-12-05T00:00:00", "stage": 1,
            "user": "test",
            "subject": {"kind": "flag", "id": "F0001", "wall_ids": ["M0001"]},
            "action": ACTIONS_ADD_WALL,
            "payload": {"add": {"id": "M0001", "orient": "v", "c": 300.0, "mm": 200, "a": 0.0, "b": 100.0}},
            "prev": None, "session": "test",
        }
    ]
    new_walls, stats = apply_decisions(walls, decisions)
    assert len(new_walls) == 2
    m1 = next(w for w in new_walls if w["id"] == "M0001")
    assert m1["src"] == "manual"
    assert m1["mm"] == 200
    assert stats["added"] == 1


def test_defer_counts():
    walls = [_make_wall("V0001", "v", 100.0, 120, 0.0, 50.0)]
    decisions = [
        {
            "schema": 1, "ts": "2026-12-05T00:00:00", "stage": 1,
            "user": "test",
            "subject": {"kind": "flag", "id": "F0001", "wall_ids": []},
            "action": ACTIONS_DEFER,
            "payload": {},
            "prev": None, "session": "test",
        }
    ]
    _, stats = apply_decisions(walls, decisions)
    assert stats["deferred"] == 1
    assert len(walls) == 1


def test_chain_prev_hash():
    records = [
        {"schema": 1, "ts": "2026-12-05T00:00:00", "stage": 1, "user": "test",
         "subject": {"kind": "flag", "id": "F0001", "wall_ids": ["V0002"]},
         "action": ACTIONS_NOT_WALL, "payload": {"remove": ["V0002"]},
         "prev": None, "session": "test"},
        {"schema": 1, "ts": "2026-12-05T00:01:00", "stage": 1, "user": "test",
         "subject": {"kind": "flag", "id": "F0002", "wall_ids": ["V0001"]},
         "action": ACTIONS_THICKNESS, "payload": {"id": "V0001", "mm": 150},
         "prev": None, "session": "test"},
    ]
    _compute_prev_chain(records)
    assert records[0]["prev"] is None
    rec1_text = _canonical_json(records[0])
    expected_prev = _sha256_text(rec1_text)
    assert records[1]["prev"] == expected_prev


def test_canonical_json_stable():
    obj = {"b": 2, "a": 1, "nested": {"z": "щ", "y": [3, 1]}}
    cj = _canonical_json(obj)
    assert cj == '{"a": 1, "b": 2, "nested": {"y": [3, 1], "z": "щ"}}'


def test_flag_has_no_stage_or_user():
    """Verify that flags built by s3_flags contain no stage or user fields."""
    from walls_2.s3_flags import _geom_short_wall, _make_flag
    geom = _geom_short_wall({"orient": "v", "c": 100.0, "mm": 120.0, "a": 0.0, "b": 10.0})
    flag = _make_flag("short_wall", 1.0, 2.0, "test", ["V0001"], geom)
    assert "stage" not in flag
    assert "user" not in flag
    assert flag["schema"] == 1


def test_lock_diff_is_int():
    """Verify that apply_decisions produces integer counts for diff removed/added/changed."""
    walls = [
        _make_wall("V0001", "v", 100.0, 120, 0.0, 50.0),
        _make_wall("V0002", "v", 150.0, 200, 10.0, 40.0),
        _make_wall("V0003", "v", 200.0, 100, 0.0, 60.0),
    ]
    decisions = [
        {
            "schema": 1, "ts": "2026-12-05T00:00:00", "stage": 1,
            "user": "test",
            "subject": {"kind": "flag", "id": "F0001", "wall_ids": ["V0002"]},
            "action": ACTIONS_NOT_WALL,
            "payload": {"remove": ["V0002"]},
            "prev": None, "session": "test",
        }
    ]
    _new_walls, stats = apply_decisions(walls, decisions)
    assert isinstance(stats["removed"], int)
    assert stats["removed"] == 1
    assert isinstance(stats["added"], int)
    assert isinstance(stats["changed"], int)