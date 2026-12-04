# ADR-002: State Persistence Mechanism for Walls-2

## Context
AI agent sessions lose context across restarts, branch switches, and machine changes. A filled STATE.md as a second source of truth conflicts with `.kilo/memory.json` and creates drift. Copier-rendered, tracked, committed state files cause update conflicts and accidental commits of mutable state.

## Decision
Adopt a non-versioned, gitignored state mechanism:
- `activeContext.md` — untracked, gitignored, NOT in agent-ignore.txt; holds current session context and fingerprints.
- `progress.md` — append-only, gitignored; holds stage history.
- Freshness gate (`scripts/freshness_gate.py`) validates state before `/resume` and at `/ship` entry.
- `.kilo/memory.json` remains the single source of truth; no duplicate state store.

## Storage Mode
- **Default:** gitignored-local (per-checkout, per-machine).
- **Alternative (team mode):** committed per-branch — requires explicit ADR amendment and audience declaration.

## Audience
- Personal (default) or team. Team mode requires committed storage and shared fingerprint policy.

## Stage Semantics
- `stage=done` is set ONLY after successful `/ship` (post squash-merge / switch to main).
- Gate order: `/resume` (entry) → `/ship` entry (before commits) → post-`/ship` verification.
- No bypass; gate failures block progression.

## Gitignored Policy
- Category-tagged allowlist: `runtime` (.env*, caches), `generated` (output/, build/), `state` (.kilo/memory.json, work/, known inputs).
- State-relevant gitignored files are fingerprinted (content-hash), not required absent.
- Own memory files (activeContext.md, progress.md) excluded from checks.
- `git add -A` is forbidden before gate; use read-only scan (`git status --porcelain --ignored=matching`) + filter.

## Consequences
- Copier updates never conflict with local state.
- Resume is deterministic: exact state copy at handoff.
- Gate runs outside CI or with `tolerate-absent` to avoid pipeline breakage.
- Second source of truth (STATE.md) is prohibited.

## Status: Accepted