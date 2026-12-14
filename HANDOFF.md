# Agent handoff

Responsibility: give the next contributor a short, temporary starting point. Link to canonical project memory rather than duplicating it; refresh or replace this handoff when work moves on.

- As of / prepared by: 2026-12-14 / Hermes engineering manager
- Goal for next contributor: finish T-003 web/chat parity, then complete PostgreSQL-backed T-001/T-002 verification; do not claim RLS or production data-residency readiness from SQLite tests.
- Read first: `SPEC.md`; `DECISIONS.md` D-001, D-003, D-004, D-006, D-008, D-010; `TASKS.md` T-001/T-003; `docs/product/SECURITY.md`; `docs/product/MVP.md` A01-A04, A10, A14.
- Completed since the last handoff: Phase 0 approved; Rwanda selected; product docs extracted to `docs/product/`; T-001 principal-bound authorization and membership-linked audit; T-002 proposal/approval/execution/idempotency service; T-003 tenant-scoped customer list/search/get and create/update through proposals with duplicate rejection. 41 tests pass using synthetic data in SQLite.
- Immediate next action: add web/chat UI and manual/chat policy parity for customer operations, then run PostgreSQL-backed migration/transaction-isolation verification when Docker/PostgreSQL is available.
- Blockers / risks: Docker Desktop engine is unavailable. PostgreSQL/RLS has not been tested. Copilot no-tools behavior is still unverified; no external-agent write mode was used.
- Human decision or approval needed: T-001 approved. No additional product decision needed for this review; production data-flow and hosting require Rwanda legal/DPO review.
