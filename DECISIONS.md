# Decision log

Responsibility: preserve durable choices and why they were made. Put requirements in `SPEC.md` and work status in `STATE.md` or `TASKS.md`.

## D-001 — Modular monolith and provisional web stack
- Date/status: 2026-12-14; T-001 stack selected, server-rendered UI remains provisional.
- Context and forces: one backend must serve native and dynamic modules through the same authorization path; avoid speculative infrastructure.
- Decision: use one modular backend and PostgreSQL. Django 5.2.20 is the selected foundation for T-001; begin with server-rendered UI and a small typed API. Defer React unless team standards or validated UI needs justify it.
- Rationale: lowest operational complexity for the first vertical slice; no microservices, broker, graph DB, or multi-agent runtime.
- Alternatives considered: Django/DRF plus React from day one; distributed services.
- Consequences / follow-up: current tests use SQLite with synthetic data only; verify the production PostgreSQL path and RLS/transaction context before relying on them.

## D-002 — Hybrid dynamic storage
- Date/status: 2026-12-14; plan approved.
- Context and forces: dynamic fields need flexibility, but uniqueness, relationships, filtering, and tenant isolation must remain enforceable.
- Decision: relational, versioned module metadata; tenant-scoped JSONB record payloads; typed relational relationships; and database-enforced unique-value projection for declared unique fields. Start with bounded field/filter types. No tenant/model-generated DDL.
- Rationale: JSONB alone cannot safely provide the required generic uniqueness and references; EAV adds query/type complexity; per-module tables make schema lifecycle and DDL unsafe.
- Alternatives considered: pure JSONB, EAV, physical table per dynamic module.
- Consequences / follow-up: define canonical normalization, null/missing behavior, stable field IDs, typed reference constraints, and safe additive-version semantics before implementation.

## D-003 — Shared tenant-scoped relational storage
- Date/status: 2026-12-14; plan approved.
- Context and forces: initial product needs straightforward operation while making tenant escape difficult.
- Decision: shared PostgreSQL tables with non-null tenant identifiers, server-derived tenant context, authorization in domain/repository boundaries, and composite tenant-scoped constraints. Use PostgreSQL RLS as defense in depth only with transaction-local context, a non-owner runtime role, and connection-pool tests.
- Rationale: balances simplicity and isolation without treating RLS as the only control.
- Alternatives considered: per-tenant database/schema; application-only scoping; RLS-only scoping.
- Consequences / follow-up: test missing context, pooled connection reuse, joins, workers, reports, and runtime-role bypass before rollout.

## D-004 — Exact approval and repeat-safe execution
- Date/status: 2026-12-14; implemented in T-002 with 14 passing tests; PostgreSQL concurrency verification pending.
- Context and forces: human authority, stale proposals, revocation, and duplicate requests must be handled deterministically.
- Decision: proposals remain separate from records; approvals bind tenant, actor/origin, operation/schema version, canonical payload hash, target versions, and expiry. Execution reauthorizes and serializes relevant membership/schema/target changes, atomically claims the proposal, applies domain changes, writes audit, and persists an idempotent result in one transaction.
- Rationale: approval is not a permission grant; replay and time-of-check/time-of-use races must not create duplicate or unauthorized effects.
- Alternatives considered: prompt-based confirmation without a persisted exact proposal; app-only replay checks.
- Consequences / follow-up: implement transaction and concurrent-race tests before chat mutations; external side effects remain out of the first slice.

## D-005 — Minimal AI routing
- Date/status: 2026-12-14; plan approved.
- Context and forces: model flexibility is needed without giving the model operational authority or adding costly runtime complexity.
- Decision: fake adapter first; one provider-independent adapter boundary later; deterministic backend owns policy, validation, queries, calculations, and execution. Use static task-based model routing only after evaluation; no separate specialist processes in the first slice.
- Rationale: avoids provider lock-in and unbounded agents while preserving manual fallback.
- Alternatives considered: multiple autonomous specialist agents; model-decided authorization; live-provider dependency in core tests.
- Consequences / follow-up: minimize prompts, record only safe usage metrics, and evaluate data processing/transfer before sending personal data to any provider.

## D-006 — Rwanda first market and personal-data residency gate
- Date/status: 2026-12-14; Rwanda selected by owner; legal implementation details require qualified review.
- Context and forces: Rwanda is the first pilot market. The Data Protection & Privacy Office's published law text says personal data is stored in Rwanda and storage outside Rwanda is permitted only with a valid registration certificate authorizing it; its guidance also sets conditions for transfers outside Rwanda and written contracts for relevant third-party access/transfers. See https://dpo.gov.rw/dpp-law/sharing-transferstorage-and-retention-of-personal-data and https://dpo.gov.rw/dpp-law/registration-of-a-data-controller-and-a-data-processor.
- Decision: default personal-data storage to Rwanda. Before production, inventory database, files, backups, logs, support access, model prompts, and messaging flows; obtain legal/DPO confirmation of registrations, transfer/storage authorization, and contracts as applicable. Do not assume a foreign cloud or AI API is permitted.
- Rationale: data residency and transfer constraints affect provider choice and model routing; the exact legal application is not decided by this architecture plan.
- Alternatives considered: choose a foreign managed provider first and seek approval later; assume consent alone covers every flow.
- Consequences / follow-up: keep deployment boundaries portable; production provider selection and personal-data processing remain gated. This is not a legal opinion.

## D-007 — Web first; Telegram gated
- Date/status: 2026-12-14; plan approved.
- Context and forces: remote operation is valuable, but identity linking, replay, and cross-border data flows need proven controls.
- Decision: web UI and web chat first using the common backend; Telegram only after backend security and Rwanda data-flow review. Future linking must bind to an existing authenticated account through a short-lived single-use flow; chat ID/phone number alone is not authority.
- Rationale: proves the backend before adding webhook and messaging risk.
- Alternatives considered: production Telegram integration in the first slice.
- Consequences / follow-up: test webhook authenticity, deduplication, unlink/revocation, and exact approval presentation before enabling.

## D-008 — Principal-bound authorization and membership-linked audit
- Date/status: 2026-12-14; T-001 security review addressed.
- Context and forces: a tenant context is a derived scope, not a grant; audit rows must not allow inconsistent tenant/actor pairs; environment mistakes must fail closed.
- Decision: authorization requires an authenticated Principal bound to the server-resolved TenantContext; audit events reference the Membership (and therefore derive tenant and actor through that row); APP_ENV must be explicit and production refuses SQLite; audit resource IDs are opaque UUIDs; audit updates/deletes are blocked through the model and queryset.
- Rationale: prevents forged context use, removes redundant tenant/actor columns, and keeps audit consistency enforceable by foreign keys while retaining application-level append-only checks.
- Alternatives considered: trusting context alone; storing tenant/actor separately without consistency checks; defaulting APP_ENV to local.
- Consequences / follow-up: PostgreSQL verification must confirm constraints, transaction behavior, and append-only DB controls; application-level append-only remains until a DB trigger is proven.

## D-010 — Tenant-scoped customer reads and exact-name uniqueness
- Date/status: 2026-12-14; T-003 customer backend slice implemented with 5 tests.
- Context and forces: customer lists/search must never leak another tenant; duplicate names need deterministic handling without partial writes.
- Decision: customer reads are scoped by the server-resolved tenant and permissioned; create/update go through proposals; customer name is unique per tenant using a database constraint; duplicate or cross-tenant targets fail without partial writes.
- Rationale: simple, enforceable invariants for the first native domain; avoids case-folding ambiguity until a normalization decision is approved.
- Alternatives considered: no uniqueness constraint; application-only duplicate checks; case-insensitive uniqueness by default.
- Consequences / follow-up: define display/normalization policy and decide whether case-insensitive uniqueness is required; add UI/chat parity and PostgreSQL verification.

## D-011 — Server-rendered web and deterministic fake-model chat
- Date/status: 2026-12-14; T-003 web/chat slice implemented with 7 tests.
- Context and forces: the first usable slice needs a manual web path and a chat path that share the same authorization and proposal rules without depending on a paid model.
- Decision: server-rendered Django views for customer list/search/proposal flows; chat uses a deterministic fake-model adapter that emits narrow intents; all mutations still require approval and execution; unsupported input falls back to manual guidance.
- Rationale: proves the backend and UX path before adding provider/model complexity; keeps model output as untrusted input.
- Alternatives considered: direct chat mutations without proposals; a live model adapter in the first slice; separate chat-only business logic.
- Consequences / follow-up: add malformed/unavailable adapter behavior and policy-parity tests in T-006; verify PostgreSQL and deployment.

## D-012 — Bounded declarative module definitions and owner-gated activation
- Date/status: 2026-12-14; T-004 backend slice implemented with 9 tests.
- Context and forces: the module engine must allow safe extensions without arbitrary code, direct DB writes, or activation bypassing approval.
- Decision: module definitions are validated, bounded JSON (schema version 1; bounded scalar/enum/reference fields; optional list/access metadata) and stored as a draft with a canonical SHA-256 definition hash. Activation is an owner-approved `module.activate` proposal; the execution handler re-reads the draft, rechecks the hash and status, and refuses another active module with the same tenant/key.
- Rationale: keeps the engine declarative and approval-gated while avoiding dynamic code execution and ad-hoc database changes.
- Alternatives considered: unrestricted JSON definitions, executable module code, direct activation by a manager, or editing the active definition in place.
- Consequences / follow-up: add module UI and version/evolution later; T-005 equipment records will consume the first bounded definition; verify PostgreSQL constraints/transactions and RLS before rollout.

## D-013 — Module-bound equipment records with tenant-scoped typed validation
- Date/status: 2026-12-14; T-005 backend slice implemented with 10 tests.
- Context and forces: equipment needs typed dynamic records, a customer relationship, unique serials, and scoped counts without inventing a second parallel business model.
- Decision: equipment records bind to the active `equipment` ModuleDefinition and are created only through an owner-approved `equipment.create` proposal. The execution handler validates string lengths/uniqueness, enum options, ISO dates, and tenant-scoped `native.customer` references; serial uniqueness is enforced per tenant and by database constraint. Scoped list/count queries use the resolved tenant; chat validates before preparing a proposal so invalid/duplicate input fails closed without a proposal or partial record.
- Rationale: keeps equipment coupled to the approved module contract while avoiding arbitrary JSON persistence and cross-tenant leaks; the approval path remains the only mutation gate.
- Alternatives considered: a standalone equipment model with no module binding, direct chat creation, unvalidated JSON storage, or application-only tenant checks.
- Consequences / follow-up: add update/delete, equipment UI, and true PostgreSQL concurrency/constraint tests; T-006 fake-model failure/malformed behavior and parity hardening remain.

## D-014 — Fake-model failure/malformed modes and fail-closed chat
- Date/status: 2026-12-14; T-006 web slice implemented with 7 tests.
- Context and forces: the first chat adapter is fake, but the product must behave safely when a real model is unavailable or returns malformed output; manual management must remain available.
- Decision: `FakeModelAdapter` supports `normal`, `fail`, and `malformed` modes. The chat view catches adapter errors and non-`ChatIntent` output, returns a safe fallback, and creates no proposal or record. An adapter returning `None` is treated as unsupported input and falls back to help text; this is distinct from a model failure.
- Rationale: makes the fail-closed path testable without a provider and prevents malformed or unexpected output from being interpreted as a valid tool call.
- Alternatives considered: crashing on adapter errors, treating `None` as malformed, or silently retrying with unknown semantics.
- Consequences / follow-up: replace the fake adapter with a production adapter behind the same narrow intent boundary; add equipment dashboard/registry parity and prompt-injection tests; verify provider failure handling and logging without exposing prompts or payloads.

## D-015 — Equipment dashboard with scoped list/filter/counts
- Date/status: 2026-12-14; T-006 dashboard slice implemented with 5 tests.
- Context and forces: chat can prepare equipment proposals and compute counts, but operators need a direct read-only screen that uses the same scoped service layer.
- Decision: `GET /equipment/` renders tenant-scoped equipment records and status counts, with a status filter and pagination. It uses `list_equipment` and `equipment_counts`, so authorization and tenant scoping are unchanged; staff and unauthenticated users are denied, and invalid filters fall back to the unfiltered list with a message.
- Rationale: gives a usable manual path for verification while keeping the proposal/approval gate for mutations.
- Alternatives considered: a separate query implementation, a generic JSON table, or exposing counts only through chat.
- Consequences / follow-up: add equipment create/update forms and shared module registry parity; verify production adapter, PostgreSQL constraints/concurrency, and deployment.

## D-016 — Equipment update through manager-approved proposals
- Date/status: 2026-12-14; T-006 form slice implemented with 6 tests.
- Context and forces: equipment records need controlled edits without bypassing serial uniqueness, tenant scoping, or the approval gate.
- Decision: `equipment.update` is a manager-approved operation. The update view validates the full form with a self-excluding serial check, prepares a proposal bound to the equipment target, and execution revalidates through `update_equipment`. Cross-tenant customer references and duplicate serials are rejected before proposal creation; execution still enforces the rules atomically.
- Rationale: keeps edits behind the existing proposal/approval/execution path and prevents the form precheck from weakening the execution-time guarantee.
- Alternatives considered: direct form updates, owner-only updates, or a separate unserialized update path.
- Consequences / follow-up: add equipment delete, shared module registry parity, production adapter, and PostgreSQL constraint/concurrency verification.

## D-017 — Owner-approved equipment deletion
- Date/status: 2026-12-14; T-006 delete slice implemented with 3 tests.
- Context and forces: destructive equipment actions need a clear confirmation, tenant scoping, and a stronger approval path than ordinary edits.
- Decision: `equipment.delete` is an owner-approved operation. The list page links to a confirmation screen; POST creates a proposal bound to the equipment, and execution deletes only after owner approval. Foreign-tenant IDs return 404; staff cannot open the deletion flow.
- Rationale: makes deletion explicit and auditable while keeping the existing proposal/approval/execution and idempotency guarantees.
- Alternatives considered: direct deletion from the list, manager-approved deletion, or a hard delete without a proposal.
- Consequences / follow-up: add shared module registry parity, production adapter, and PostgreSQL constraint/concurrency verification; consider soft-delete/audit retention policy if deletion must be reversible.

## D-018 — Module-keyed operations and active-module gating
- Date/status: 2026-12-16; T-006 registry parity slice implemented with 6 tests.
- Context and forces: a shared registry must cover future modules, but exposing module operations before activation would leak capabilities and could prepare invalid proposals.
- Decision: `OperationSpec` carries a `module_key`; customer operations use `customer`, equipment operations use `equipment`, and `module.activate` is unbound. `list_operations` filters by current permission; `list_available_operations` also filters by active `ModuleDefinition` keys for the tenant. Chat capability listing uses the available set. New modules attach operations to their module key and must activate before capabilities appear.
- Rationale: keeps one authorization/proposal registry while preventing inactive modules from being offered; activation remains owner-approved and hashed.
- Alternatives considered: a global operation list with no module binding, duplicate module-specific registries, or letting the model choose actions from all definitions.
- Consequences / follow-up: production adapter, module UI/version evolution, and PostgreSQL verification. Every future module must register operations under its key and activate its module before use.

## D-019 — Production model adapter boundary and fail-closed configuration
- Date/status: 2026-12-16; T-006 adapter boundary slice implemented with 9 new tests; existing fake-model failure tests still pass.
- Context and forces: the fake adapter proves chat behavior, but it does not prove provider wiring, configuration failures, or provider output validation. A real adapter must remain behind the narrow intent boundary and must not grant model authority.
- Decision: `MODEL_ADAPTER` defaults to `fake`; `http` requires `MODEL_ADAPTER_URL` and a positive `MODEL_ADAPTER_TIMEOUT`, and production requires an HTTPS URL. Chat resolves the adapter through `get_model_adapter()`. The HTTP adapter posts `{"message": text}` and requires a JSON object with a known `action` and optional typed fields; malformed JSON, unknown actions, bad field types, and transport errors raise adapter errors. Chat turns adapter errors into a manual-dashboard fallback with no proposal or record. Unknown adapter names fail closed.
- Rationale: keeps provider choice behind a narrow contract, makes misconfiguration fail closed, and prevents provider output from bypassing validation or approval.
- Alternatives considered: hard-coding the fake adapter, direct provider calls in the view, or broad exception handling that retries or guesses intent.
- Consequences / follow-up: choose and validate a provider schema, authentication, timeout/retry policy, telemetry, and data-processing terms; add prompt-injection and evaluation tests. Do not enable `http` before Rwanda legal/DPO and provider data-flow review; this is not a provider recommendation or legal opinion.

## D-020 — Module management UI with approval-gated activation
- Date/status: 2026-12-16; T-004 module UI slice implemented with 8 tests.
- Context and forces: the module engine was usable only through backend services and chat proposals; operators needed a clear way to create a draft, preview it, and request owner approval without bypassing validation or activation rules.
- Decision: `/modules/` lists tenant drafts/active modules; `/modules/new/` accepts a bounded JSON definition and creates a draft; `/modules/<id>/preview/` shows hash, field/required/views/access summary; POST `/modules/<id>/activate/` creates an owner-approved `module.activate` proposal. There is no direct activation route. Managers can draft but lack `MODULE_ACTIVATE`; staff get 403; foreign-tenant previews redirect to the module list.
- Rationale: makes the activation path operable while preserving the existing proposal/approval/execution, hash, and tenant-isolation guarantees.
- Alternatives considered: direct activation from the UI, manager-approved activation, or a generic module editor that bypasses validation.
- Consequences / follow-up: module edit/version evolution, draft deletion policy, and PostgreSQL verification remain. The UI does not replace backend authorization or execution checks.

## D-021 — Draft-only module editing
- Date/status: 2026-12-16; T-004 draft-edit slice implemented with 6 UI tests.
- Context and forces: operators need to correct a draft before activation, but active modules must remain immutable and hashes must reflect the current definition.
- Decision: `update_module_draft` requires module-draft permission, tenant scope, draft status, and the same module key. It validates the new definition, updates label/definition, recomputes the canonical SHA-256 hash, and commits the save and audit event in one transaction. Active modules reject edits. The UI adds `/modules/<id>/edit/`; managers can edit drafts, staff get 403, and foreign-tenant edits redirect to the module list.
- Rationale: keeps draft corrections inside the bounded definition/hash model while preventing active-module changes without a future version/activation path.
- Alternatives considered: editing active definitions in place, allowing key changes, or a generic raw JSON update.
## D-022 — Draft-only deletion with audit
- Date/status: 2026-12-16; T-004 draft-deletion slice implemented with 4 UI tests.
- Context and forces: operators need to remove an unused draft without touching active modules or leaving deletion unlogged.
- Decision: `delete_module_draft` requires module-draft permission, tenant scope, and draft status; it deletes in a transaction and writes an audit event with the deleted resource ID. Active/retired modules reject deletion. The UI adds a confirmation page at `/modules/<id>/delete/`; staff get 403 and foreign-tenant deletions redirect to the module list. This is a hard delete, not soft deletion.
- Rationale: keeps draft cleanup explicit and auditable while preserving active-module immutability and the PROTECT relationship to equipment records.
- Alternatives considered: soft-delete status, deleting without audit, or allowing active-module deletion after a warning.
- Consequences / follow-up: retention/legal policy for deleted definitions, version history/evolution, and PostgreSQL verification remain. Equipment PROTECT means a draft with dependent records would fail closed rather than delete silently.

## D-023 — Module definition version history
- Date/status: 2026-12-17; T-004 version-history slice implemented with 3 tests.
- Context and forces: draft edits replace the current definition, so prior draft content was not recoverable; operators need an auditable history without changing the current one-row-per-key model or active-module rules.
- Decision: `ModuleDefinitionVersion` stores an immutable snapshot (version number, normalized definition, hash, creator, timestamp) for every draft creation and draft edit. The current `ModuleDefinition` remains authoritative; versions cascade when a draft is deleted; preview shows the count and history. Editing active modules remains blocked. Historical-version restore/activation is not implemented yet.
- Rationale: preserves prior definitions and hashes while avoiding a schema/constraint migration that would require redefining active-module uniqueness and equipment binding.
- Alternatives considered: multiple current module rows per key, a separate revision table with activation of old rows, or audit-only history without definition snapshots.
- Consequences / follow-up: restore/activate a historical version, backfill versions for drafts created before this migration, and PostgreSQL verification remain.
