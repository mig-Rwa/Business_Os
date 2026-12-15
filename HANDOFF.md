# Agent handoff

Responsibility: give the next contributor a short, temporary starting point. Link to canonical project memory rather than duplicating it; refresh or replace this handoff when work moves on.

- As of / prepared by: 2026-12-14 / Hermes engineering manager
- Goal for next contributor: implement T-006 fake-model failure/malformed and parity hardening, then complete PostgreSQL-backed verification before rollout.
- Read first: `SPEC.md`; `DECISIONS.md` D-001, D-003, D-004, D-006, D-008, D-010, D-011, D-012, D-013; `TASKS.md` T-005/T-006; `docs/product/SECURITY.md`; `docs/product/MVP.md` A01-A11, A13-A15.
- Completed since the last handoff: Phase 0 approved; Rwanda selected; product docs extracted to `docs/product/`; T-001 principal-bound authorization and membership-linked audit; T-002 proposal/approval/execution/idempotency service; T-003 tenant-scoped customer operations plus web dashboard and fake-model chat with manual fallback; T-004 bounded module definitions with exact hashes and owner-approved activation; T-005 equipment records tied to the active module with typed validation, scoped customer references, unique serials, and scoped counts/list. 67 tests pass using synthetic data in SQLite.
- Immediate next action: implement T-006 fake-model failure/malformed behavior and chat parity hardening; then add PostgreSQL-backed migration/transaction/concurrency verification when Docker/PostgreSQL is available.
- Blockers / risks: Docker Desktop engine is unavailable. PostgreSQL/RLS has not been tested. Copilot no-tools behavior is still unverified; no external-agent write mode was used.
- Human decision or approval needed: T-001 approved. No additional product decision needed for this review; production data-flow and hosting require Rwanda legal/DPO review.
