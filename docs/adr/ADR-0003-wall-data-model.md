# ADR-003: Wall Data Model — Vector JSON as Single Source of Truth

## Context
The project extracts walls from PDF floor plans. Early versions considered multiple representations: raster masks, SVG, and JSON. Raster masks (regions.npy) were used as intermediate artifacts but leaked into multiple stages, creating ambiguity about the canonical wall representation. Code modules read/write walls in inconsistent formats (some use `vertices`, others use `orient/c/mm/a/b`).

## Decision
Establish `walls_vN.json` as the **single source of truth** for wall geometry across all stages:
- **Schema §3.1 (wall)**: mandatory `id` (string, unique) and `vertices` (array of [number, number] in points). This is the canonical format for storage, exchange, and validation.
- **Internal computation format** (`orient`, `c`, `mm`, `a`, `b`) is permitted only inside `s1_walls.py` and `s4_apply.py` for algorithmic convenience. It must be converted to/from `vertices` at module boundaries.
- **SVG** (`walls_vN.svg`) is a read-only visualization artifact (color by thickness, `<title>` with id). It must never be parsed back into wall data.
- **Raster artifacts** (`page.png`, `regions.npy`) are stage-local intermediates:
  - `page.png` — background image for visual review, opacity 0.35.
  - `regions.npy` — intermediate mask used **only by stage 4 (rooms/contours)** for flood-fill. No other stage may read or write it.
- **Versioning**: `walls_vN.json` carries `N` (1, 2, ...). Each freeze (stage 1 LOCK) increments `N`. `walls_v0.json` is the auto-extracted pre-review model.

## Consequences
- All 7 SPEC stages reference `walls_vN.json` as input or output; no stage reads SVG or regions.npy for wall geometry.
- Module contracts: `s1_walls` outputs `walls_v0.json` (vertices); `s4_apply` reads/writes `walls_vN.json` (vertices); `s6_openings`, `s7_contours`, `s8_classify` read `walls_vN.json` (vertices).
- `regions.npy` is removed from stages 0, 1, 3 tables and detailed sections; appears only in stage 4.
- LOCK diff (§3.6) counts wall objects by `id` — integers, not object dumps.
- Drift between internal format and stored JSON is prevented by schema validation at module boundaries.

## Status: Accepted