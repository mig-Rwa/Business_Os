# Agent handoff

Responsibility: give the next contributor a short, temporary starting point. Link to canonical project memory rather than duplicating it; refresh or replace this handoff when work moves on.

- As of / prepared by: 2026-12-14 / Hermes engineering manager
- Goal for next contributor: implement T-005 equipment records, then finish T-006 fake-model failure/malformed and parity hardening; complete PostgreSQL-backed verification before rollout.
- Read first: `SPEC.md`; `DECISIONS.md` D-001, D-003, D-004, D-006, D-008, D-010, D-011, D-012; `TASKS.md` T-004/T-005/T-006; `docs/product/SECURITY.md`; `docs/product/MVP.md` A01-A11, A13-A15.
- Completed since the last handoff: Phase 0 approved; Rwanda selected; product docs extracted to `docs/product/`; T-001 principal-bound authorization and membership-linked audit; T-002 proposal/approval/execution/idempotency service; T-003 tenant-scoped customer operations plus web dashboard and fake-model chat with manual fallback; T-004 bounded module definitions with exact hashes and owner-approved activation. 57 tests pass using synthetic data in SQLite.
- Immediate next action: implement T-005 equipment dynamic records, typed customer relationship, unique serials, and scoped counts; then T-006 fake-model failure/malformed and parity hardening. Add PostgreSQL-backed migration/transaction-isolation verification when Docker/PostgreSQL is available.
- Blockers / risks: Docker Desktop engine is unavailable. PostgreSQL/RLS has not been tested. Copilot no-tools behavior is still unverified; no external-agent write mode was used.
- Human decision or approval needed: T-001 approved. No additional product decision needed for this review; production data-flow and hosting require Rwanda legal/DPO review.
