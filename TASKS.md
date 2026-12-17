# Task list

Responsibility: track actionable work, owners, dependencies, and completion. Reference requirements and decisions instead of copying them here.

## Tasks

- [x] T-000 — Complete Phase 0 product/architecture discovery and select Rwanda as the first-market target.
  - Owner: Engineering manager / product owner
  - Depends on: Product brief review
  - Acceptance reference: `SPEC.md`; `docs/product/MVP.md`; Rwanda DPO evidence recorded in D-006
  - Decision references: D-001 through D-007

- [ ] T-001 — Tenant identity, membership, authorization, and audit foundation.
  - Owner: Engineering team (TBD)
  - Status: Implementation and security review complete; T-001 approved by owner on 2026-12-14. Principal-bound authorization, membership-linked audit, fail-closed APP_ENV, opaque audit resource IDs, and append-only queryset/model tests are implemented. PostgreSQL/RLS verification is pending a local database service.
  - Depends on: Owner approval received; write-enabled external-agent workflow remains unvalidated and is not being used.
  - Acceptance reference: `SPEC.md` quality constraints; A01, A02, A14 in `docs/product/MVP.md`; tests for missing tenant context, cross-tenant IDs, restricted fields, and revocation before execution.
  - Decision references: D-003, D-004, D-006, D-008

- [ ] T-002 — Exact proposal, approval, execution, audit, and idempotency service.
  - Owner: Engineering team (TBD)
  - Status: Implementation and tests complete; 14 proposal/approval/execution tests pass. PostgreSQL transaction-isolation and concurrency verification is pending a local database service.
  - Depends on: T-001
  - Acceptance reference: A03, A04, A10, A14; concurrent approval claim, changed payload/target, expiry, replay, transaction rollback, and revocation-race tests.
  - Decision references: D-004, D-008

- [ ] T-003 — Native customer domain operations and common typed registry.
  - Owner: Engineering team (TBD)
  - Status: Customer web/chat slice implemented: login, tenant-scoped list/search, create/update proposal flows, approve/execute/reject, and fake-model chat with manual fallback. Full policy-parity hardening and malformed/failure cases remain.
  - Depends on: T-001; T-002 for mutation paths
  - Acceptance reference: A01-A04 as applicable; duplicates, search/list scope, and manual/chat policy parity.
  - Decision references: D-001, D-003, D-004, D-010, D-011

- [x] T-004 — Declarative module draft, validation, preview, version, and approval-gated activation.
  - Owner: Engineering team (TBD)
  - Status: Backend and UI slice implemented: bounded JSON validation, exact definition hash, draft-only storage, tenant-scoped preview, owner-approved `module.activate` execution, module management UI for list/create/preview/edit/delete/activation-proposal, draft-only editing with hash recomputation, draft deletion with audit, and immutable version history for every draft create/edit. Managers can create/edit/delete drafts but cannot propose activation; staff cannot open module UI; preview/edit/delete/activation are tenant-scoped. Historical restore/activation and true concurrent PostgreSQL tests remain.
  - Depends on: T-001; T-002 for approval-gated execution
  - Acceptance reference: A05, A06, A09, A15; drafts expose no tools; exact definition hash; activation atomic; only a bounded additive optional change initially.
  - Decision references: D-002, D-004, D-012, D-020, D-021, D-022, D-023

- [x] T-005 — Equipment dynamic records, typed customer relationship, unique serials, and scoped counts.
  - Owner: Engineering team (TBD)
  - Status: Backend slice implemented: equipment records bound to the active `equipment` module definition, typed string/enum/date/reference validation, tenant-scoped customer references, unique per-tenant serials, owner-approved creation, manager-approved updates, owner-approved deletion, web dashboard/forms, scoped list/count queries, and chat preparation with pre-proposal validation. No true concurrent PostgreSQL test yet.
  - Depends on: T-001; T-002; T-004
  - Acceptance reference: A07, A08, A13; concurrent duplicate serial, wrong-type/cross-tenant/dangling reference, invalid date, rollback, and fixture-count tests.
  - Decision references: D-002, D-003, D-013

- [x] T-006 — Web dashboard and web chat using the same registry, with fake-model failure and malformed-output behavior.
  - Owner: Engineering team (TBD)
  - Status: Web slice implemented: customer and equipment dashboards with list/filter/scoped counts, equipment create/update/delete forms with owner/manager approval, proposal flows, chat using the same services/proposals, and fake-model `normal`/`fail`/`malformed` modes. Model failures and non-intent output fail closed with a manual-dashboard fallback; an adapter returning `None` is treated as unsupported input, not a model error. Shared operation registry now carries module keys and active-module gating. A provider-independent HTTP adapter boundary, HTTPS/URL/timeout settings, and fail-closed factory behavior are implemented; provider schema/auth/data processing and PostgreSQL verification remain.
  - Depends on: T-003-T-005
  - Acceptance reference: A02, A11, A15; model unavailable/malformed, prompt injection, and manual fallback tests.
  - Decision references: D-001, D-005, D-014, D-015, D-016, D-017, D-018, D-019

- [ ] T-007 — Telegram identity linking and webhook integration after backend and Rwanda data-flow gates.
  - Owner: Engineering team (TBD)
  - Depends on: T-001-T-006; legal/DPO review of provider and personal-data flows.
  - Acceptance reference: A12; verified linking, webhook authenticity, duplicate delivery, unlinked user denial, unlink/revocation, and exact remote approval tests.
  - Decision references: D-006, D-007

## Gates
- No production personal-data storage/transfer outside Rwanda before applicable legal/DPO review and authorization.
- No Copilot write-enabled run until its tool restrictions are verified; no agent write mode until validated in a disposable repository and explicitly authorized.
- No production rollout until tenant isolation, authorization, idempotency, privacy, backup/restore, and operational gates pass.
