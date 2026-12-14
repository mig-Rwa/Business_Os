# Specification

Responsibility: define the approved outcome and how acceptance is judged. Product source documents remain in `docs/product/`; design decisions and work status live in their own files.

## Problem and intended outcome
- Problem: organisations rely on disconnected tools and rigid business software, while custom operational workflows are expensive to build.
- Intended outcome: a conversation-first business OS combining strongly defined native modules with tenant-defined declarative modules, while preserving trustworthy records and human authority.

## Scope
### In scope
- First vertical slice for a single Rwanda pilot market.
- Tenant identity, memberships, minimal roles/permissions, audit, exact proposals/approvals, and idempotent execution.
- Native customer CRUD/search with duplicate handling.
- Dynamic equipment module: required name, tenant/module-unique serial, status, optional next-service date, optional customer reference; validated draft, preview, approval-gated activation, records, basic views and counts.
- One operation registry shared by manual web UI and web chat; fake model/test transport first.

### Out of scope
- Full ERP, autonomous business mutations, unrestricted generated code/SQL, general workflow automation, statutory accounting/payroll, payments, contracts, multi-jurisdiction launch, and production Telegram until the backend and data-flow gates pass.

## Requirements
### Functional
- [ ] Resolve active tenant from an authenticated membership; never trust model-supplied tenant identity.
- [ ] Enforce resource, record, field, and operation permissions in backend services for every interface.
- [ ] Keep proposals separate from operational records; approval binds the exact payload/version and is revalidated at execution.
- [ ] Provide native customer operations and an approved declarative equipment module through the common registry.
- [ ] Preserve manual operation when the model is unavailable or malformed.

### Quality attributes and constraints
- Tenant isolation, default-deny authorization, auditable and repeat-safe writes, safe failures, and no cross-tenant disclosure.
- Dynamic definitions are declarative and bounded; no arbitrary code, SQL, HTML, or model-generated DDL.
- Rwanda is the initial market. Any personal-data storage or processing outside Rwanda is gated on legal/DPO review and applicable authorization; see `DECISIONS.md` D-006.
- No production readiness or provider performance claims based on mocks.

## Acceptance criteria
- [ ] First-slice scenarios A01-A11 and A13-A15 from `docs/product/MVP.md` pass; A12 is deferred to the Telegram stage.
- [ ] Security tests cover cross-tenant IDs and relationships, revocation, stale/replayed approvals, concurrent execution and uniqueness, malformed model output, and prompt injection.
- [ ] Manual UI and chat policy parity is verified; deterministic counts match fixtures.
- [ ] Rwanda data-flow, registration, hosting, and provider conditions are reviewed before production personal data is used.

## Open questions
- Confirm MVP account authentication and minimum role/field-policy model.
- Confirm serial normalization and module-reference/archive semantics.
- Confirm Rwanda hosting and model/provider data-flow route with qualified counsel/DPO.
- Confirm whether the first release supports only additive optional schema changes (recommended) or defers all post-activation changes.
