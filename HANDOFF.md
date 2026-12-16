# Agent handoff

Responsibility: give the next contributor a short, temporary starting point. Link to canonical project memory rather than duplicating it; refresh or replace this handoff when work moves on.

- As of / prepared by: 2026-12-16 / Hermes engineering manager
- Goal for next contributor: continue production hardening and PostgreSQL-backed verification; do not start T-007 until the Rwanda legal/DPO and provider data-flow gates are complete.
- Read first: `SPEC.md`; `DECISIONS.md` D-001, D-003, D-004, D-006, D-008, D-010, D-011, D-012, D-013, D-014, D-015, D-016, D-017, D-018; `TASKS.md` T-006/T-007; `docs/product/SECURITY.md`; `docs/product/MVP.md` A01-A11, A13-A15.
- Completed since the last handoff: Phase 0 approved; Rwanda selected; product docs extracted to `docs/product/`; T-001 principal-bound authorization and membership-linked audit; T-002 proposal/approval/execution/idempotency service; T-003 tenant-scoped customer operations plus web dashboard and fake-model chat with manual fallback; T-004 bounded module definitions with exact hashes and owner-approved activation; T-005 equipment records tied to the active module with typed validation, scoped customer references, unique serials, scoped counts/list, and owner-approved create/update/delete; T-006 web slice with customer/equipment dashboards, equipment create/update/delete forms, fake-model normal/fail/malformed modes, fail-closed chat behavior, and a module-keyed operation registry with active-module gating. 94 tests pass using synthetic data in SQLite.
- Immediate next action: implement a production model adapter behind the narrow intent boundary, then add PostgreSQL-backed migration/transaction/concurrency verification when Docker/PostgreSQL is available; keep T-007 blocked on legal/DPO and provider data-flow review.
- Blockers / risks: Docker Desktop engine is unavailable. PostgreSQL/RLS has not been tested. Copilot no-tools behavior is still unverified; no external-agent write mode was used.
- Human decision or approval needed: T-001 approved. No additional product decision needed for this review; production data-flow and hosting require Rwanda legal/DPO review.
