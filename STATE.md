# Current state

Responsibility: show the present project position and immediate blockers. This is a snapshot, not a history or task inventory.

- As of: 2026-12-14
- Current phase/status: Phase 1 / T-003 customer backend slice implemented; T-001/T-002 verification and UI/chat remain. Phase 0 is approved; Rwanda is the first-market target.
- Progress summary: Product docs are available under `docs/product/`. Django 5.2.20 foundation includes principal-bound authorization, membership-linked audit, exact proposals/approvals, execution/idempotency records, tenant-scoped customer list/search/get, create/update through proposals, duplicate rejection, and migrations. 41 tests pass on SQLite using synthetic data.
- Blockers or risks: Docker Desktop engine is unavailable, so PostgreSQL/RLS, transaction isolation, and database-level append-only behavior are not verified. No production personal data is used. Copilot's CLI exposed tool definitions in its purported no-tools run; no requests or file changes occurred, but do not use it for writes until the adapter is verified. External-agent write mode remains unvalidated and unused.
- Next milestone (reference TASKS.md IDs): Complete PostgreSQL-backed T-001/T-002 verification, then finish T-003 UI/chat parity and proceed to T-004.
- Canonical references: `docs/product/` (source vision/requirements/security); `SPEC.md`; `DECISIONS.md`; `TASKS.md`; `HANDOFF.md`; `USAGE.jsonl`.
