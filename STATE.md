# Current state

Responsibility: show the present project position and immediate blockers. This is a snapshot, not a history or task inventory.

- As of: 2026-12-14
- Current phase/status: Phase 1 / T-006 web slice implemented with equipment create/update/delete forms; PostgreSQL verification remains. Phase 0 is approved; Rwanda is the first-market target.
- Progress summary: Product docs are available under `docs/product/`. Django 5.2.20 foundation includes principal-bound authorization, membership-linked audit, exact proposals/approvals, execution/idempotency records, tenant-scoped customer list/search/get, create/update through proposals, duplicate rejection, customer and equipment dashboards, equipment create/update/delete forms with owner/manager approval, chat with a deterministic fake-model adapter, bounded module definitions with exact hashes, owner-approved activation, equipment records tied to the active module, typed validation, tenant-scoped customer references, unique serials, scoped counts/list, chat equipment proposals, and fake-model fail/malformed fail-closed behavior with manual dashboard fallback. 88 tests pass on SQLite using synthetic data.
- Blockers or risks: Docker Desktop engine is unavailable, so PostgreSQL/RLS, transaction isolation, concurrency, and database-level append-only behavior are not verified. No production personal data is used. Copilot's CLI exposed tool definitions in its purported no-tools run; no requests or file changes occurred, but do not use it for writes until the adapter is verified. External-agent write mode remains unvalidated and unused.
- Next milestone (reference TASKS.md IDs): Complete T-007 Telegram/identity work only after the Rwanda legal/DPO and provider data-flow gates; otherwise continue production hardening and PostgreSQL-backed verification.
- Canonical references: `docs/product/` (source vision/requirements/security); `SPEC.md`; `DECISIONS.md`; `TASKS.md`; `HANDOFF.md`; `USAGE.jsonl`.
