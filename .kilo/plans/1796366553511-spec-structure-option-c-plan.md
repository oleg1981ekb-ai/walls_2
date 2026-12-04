# Plan: Spec Structure Option C — Accept Break, Update AGENTS.md

## Goal
Accept the break between old `SPEC/` structure and new domain specification (`docs/SPEC.md`), update AGENTS.md §1 to reflect new Source of Truth, and align dependent files.

## Background
- `SPEC/` directory removed from project root
- Domain specification now lives at `docs/SPEC.md`
- `INVENTORY.md` in project root
- `project.yaml` does not exist (to be created separately)
- User confirmed Option C (accept break, update AGENTS.md)

## Decisions
- AGENTS.md §1: `SPEC/spec.yaml`, `SPEC/SPEC.md` removed; `docs/SPEC.md` added as #1 SoT
- `docs/ARCHITECTURE.md` line 11 updated to point to `docs/SPEC.md`
- `.kilo/skills/understand-plan/SKILL.md` line 20 updated
- `.github/CODEOWNERS` line 8 updated or removed
- `INVENTORY.md` updated to remove references to deleted `SPEC/` files
- `docs/adr/ADR-0001-initial-setup.md` kept as historical record

## Context
- Critical items: AGENTS.md §1 (breaks `make ai-smoke` if not fixed), ARCHITECTURE.md (doc consistency)
- Optional items: CODEOWNERS, SKILL.md, INVENTORY.md
- `scripts/validate_governance.py` `check_spec()` returns early if `SPEC/spec.yaml` missing — no breakage

## Tasks
1. Update AGENTS.md §1 SoT line (replace `SPEC/spec.yaml`, `SPEC/SPEC.md` with `docs/SPEC.md`)
2. Update docs/ARCHITECTURE.md line 11 (`SPEC/` → `docs/SPEC.md`)
3. Update .kilo/skills/understand-plan/SKILL.md line 20 (`SPEC/` → `docs/SPEC.md`)
4. Update .github/CODEOWNERS line 8 (`/SPEC/` → remove or update to `/docs/`)
5. Update INVENTORY.md lines 13-15 (remove `SPEC/` references from found files list)
6. Verify `scripts/validate_governance.py` still passes (check_spec returns early when SPEC/spec.yaml missing)

## Validation
- Run `python3 scripts/validate_governance.py` — must exit 0
- Run `make ai-smoke` — must exit 0
- Verify AGENTS.md §1 reads correctly

## Open Questions
None. All decisions confirmed by user (Option C).
