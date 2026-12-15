# Current state

Responsibility: show the present project position and immediate blockers. This is a snapshot, not a history or task inventory.

- As of: 2026-12-14
- Current phase/status: Phase 1 / T-005 equipment slice implemented; T-006 and PostgreSQL verification remain. Phase 0 is approved; Rwanda is the first-market target.
- Progress summary: Product docs are available under `docs/product/`. Django 5.2.20 foundation includes principal-bound authorization, membership-linked audit, exact proposals/approvals, execution/idempotency records, tenant-scoped customer list/search/get, create/update through proposals, duplicate rejection, web dashboard, chat with a deterministic fake-model adapter, bounded module definitions with exact hashes, owner-approved activation, equipment records tied to the active module, typed validation, tenant-scoped customer references, unique serials, scoped counts/list, and chat equipment proposals. 67 tests pass on SQLite using synthetic data.
- Blockers or risks: Docker Desktop engine is unavailable, so PostgreSQL/RLS, transaction isolation, concurrency, and database-level append-only behavior are not verified. No production personal data is used. Copilot's CLI exposed tool definitions in its purported no-tools run; no requests or file changes occurred, but do not use it for writes until the adapter is verified. External-agent write mode remains unvalidated and unused.
- Next milestone (reference TASKS.md IDs): Complete T-006 fake-model failure/parity hardening, then run PostgreSQL-backed verification when available.
- Canonical references: `docs/product/` (source vision/requirements/security); `SPEC.md`; `DECISIONS.md`; `TASKS.md`; `HANDOFF.md`; `USAGE.jsonl`.
