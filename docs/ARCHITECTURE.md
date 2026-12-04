# Architecture: Walls-2

## 1. Overview
pdf_to_vector_wall_extraction

## 2. Directory Structure
- `src/walls_2/` — core application code
- `tests/` — automated unit and smoke tests
- `.kilo/` — AI agent workflows, registries, and security policies
- `scripts/` — governance validation and smoke test scripts
- `docs/SPEC.md` — spec-driven development source of truth (requirements and architecture)
- `.scratch/` — working scratch directory for temporary files and drafts

## 3. State Persistence
- `activeContext.md` — current session context, tree fingerprints, stage summary; not versioned, gitignored, not in agent-ignore.txt
- `progress.md` — append-only record of stage transitions and summaries; gitignored
- State mechanism follows ADR-0002; freshness gate at `/resume` and `/ship` entry ensures deterministic resume
- No `STATE.md` is created; `.kilo/memory.json` is the single source of truth for models and permissions
