# ADR-004: Quality Gates Live in the Repo, Not in CI

## Context
The project requires four mandatory local quality gates before any commit or merge: `ruff check .`, `pytest`, `make ai-smoke` (AI infrastructure governance), and `python scripts/freshness_gate.py` (state freshness). Previously these were assumed to run in GitHub Actions only, but no `ci.yml` workflow exists in this repository; governance validation runs via `ai-governance.yml` on PRs to `main`. Without explicit local gate enforcement, agents (and humans) skip verification and merge code that has never been checked.

## Decision
All quality gates are **mandatory local commands**, executed from the repository root before every commit (`/ship` step 2), and each must exit with code 0:
- `ruff check .`
- `pytest` (if `tests/` exists)
- `make ai-smoke`
- `python scripts/freshness_gate.py` (state freshness gate; checks clean tree and fingerprint match)

The gates are defined in the project's own Makefile / scripts, not delegated to external CI. GitHub Actions (`ai-governance.yml`) remain a supplementary governance check (secret scan, placeholder check, fail-closed validator) for PRs to `main`.

## Consequences
- A dirty tree (uncommitted tracked changes) or fingerprint mismatch fails the freshness gate; this forces agents to commit before continuing.
- `git add -A` is forbidden by the freshness gate policy; changes must be staged explicitly.
- Local `.env` absence produces only a warning in `make ai-smoke`; it is not a blocker (governance validation does not require `.env`).
- CI workflows do not replace local gates; the workflow `/ship` explicitly lists step 2 as "Quality Gate" before commit/push.
- Agents must run all four gates and require exit code 0 before proceeding to step 3 (commit).

## Status: Accepted