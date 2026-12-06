# ADR-005: Passage Detection Scope — Open Passages Are Not Bridged

## Context
On a floor plan, a "passage" is a gap in a wall where two rooms connect. During PDF extraction, the system may detect two kinds of such gaps:
1. **Open passage** (`passage=true`): a deliberate door/archway opening with no wall segment.
2. **Closed opening**: a window or door leaf that visually breaks the wall but should remain bridged.

Early code (stage 7, `s6_openings.py`) auto-bridged every gap with a virtual wall segment. This made it impossible to distinguish a real room connection (passage) from a wall that should be continuous. Reviewers had to delete false bridge walls manually.

## Decision
Open passages (`passage=true`) are **never closed with a virtual bridge** at any stage:
- **Stage 3 (`s6_openings`)**: detect passages and openings, record `id`, `wall_ids`, `geom`, `passage`. Do NOT add a wall segment for `passage=true`.
- **Stage 7 (`s10_export` / final export)**: when assembling the final model, skip any wall-creation step for flagged passages. The gap stays open; room connectivity is expressed via shared `wall_ids` on the two adjacent rooms, not via a bridge wall.
- **Stage 6 (`s9_apply` / quality gate)**: a passage remains a passage through freeze; the gate counts it as "open" and does not require a decision to close it.
- **Stage 4 (`s7_contours`)**: room contours must respect the open passage — the two rooms share an open boundary segment; no wall polygon is generated across it.
- **Schema §3.4 (opening)**: `passage: boolean` is mandatory and authoritative. `wall_ids` for a passage reference the two bounding walls; for a non-passage opening it references the single wall the opening cuts.

## Consequences
- Reviewers no longer need to manually delete bridge walls for doorways/archways.
- Room adjacency is derived from shared `wall_ids` and open boundaries, not from bridge geometry.
- Export (SVG/JSON) shows the gap; downstream tools (room counting, area) treat the two rooms as adjacent but distinct.
- The quality gate (§7, stage 3 DoD) explicitly requires: "открытый проход (passage=true) не закрыт мостиком".
- No code change required in `s6_openings.py` beyond honoring the `passage` flag; the SPEC table (§4, stage 7) must not list `s10_export` as a module that "closes passages".

## Status: Accepted