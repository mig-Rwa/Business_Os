# Architecture — proposal for engineering review

## Proposed baseline
A modular monolith with a relational database, explicit domain services and API boundaries. Consider Django/DRF + PostgreSQL + React (or a simpler web stack if justified). These are proposed choices, not approved implementation mandates. Start with one deployable backend and a simple background job mechanism only where needed (document processing, explicitly requested analysis). Do not add microservices, a graph database, a message broker or a multi-agent framework without evidence of need.

## Logical components
1. Channel adapters: authenticated web/API, Telegram webhook/linking, future WhatsApp adapter. Normalise message identity, conversation scope, deduplication and responses.
2. Identity & policy: resolve tenant and membership on server; evaluate action, resource, field and approval requirements.
3. Conversation/intelligence: route structured requests to permitted capabilities. External model adapters are replaceable. Specialist roles are logical, not separate privileged services.
4. Operation registry: typed input/output schemas, capability IDs, risk classification, permissions, handler and version. Dynamic module capabilities derive from activated validated definitions. No tool supplied by arbitrary model text.
5. Proposal & execution service: prepare typed commands, snapshot exact effects, approval policy, expiry, version checks, transaction, idempotency and audit. Approval is not a permission grant.
6. Native domain services: customer first; sales, finance and employee modules later. Strongly typed tables and invariants.
7. Dynamic module service: metadata, versions, typed validation, relationships, record operations, declarative views and migrations.
8. Presentation/reporting: web renderer and scoped reporting queries over native and dynamic data. Documents generated from validated structured records.
9. Persistence: relational DB for authoritative records and metadata. Attachments in private storage; references scoped by tenant and permission. Tenant context in jobs and audit entries.

## Data flow
Channel -> verified principal + tenant -> intent routing -> permitted operation discovery -> validation/preview -> approval if needed -> re-authorisation + transaction -> verified outcome + audit -> response. Read-only requests use the same permission layer but bypass mutation approval. Manual UI calls domain services, not the LLM.

## Dynamic storage alternatives to evaluate
- Relational metadata + JSONB record payloads + typed relational references and scoped indexes: proposed starting point; requires explicit validation, uniqueness and safe reporting design.
- EAV: flexible but complex type enforcement, joins and reporting.
- Physical tables per module: stronger SQL constraints but lifecycle and migration complexity; no model-generated DDL.
Compare on tenant enforcement, unique field constraints, relationship integrity, query complexity, versioning, migrations and cost. Prototype the highest-risk assumptions before selecting. Native financial and employee invariants must not depend on free-form JSON alone.

## Architecture decisions Hermes must challenge
- Tenant isolation model (shared tables + scoped constraints and possible DB row-level security vs alternatives); prove fail-closed behavior for queries, joins, workers and files.
- Auth/session/linking mechanism and approval replay handling.
- Transaction boundary for approval execution and idempotency; external side effects and recovery.
- Dynamic record storage and cross-module relationships; query/filter/report capability limits.
- Provider/model selection by benchmark and data sensitivity; structured tool calling and fallback behavior.
- Frontend rendering strategy and accessibility; avoid generic UI complexity before one module works.
- Deployment, backup/restore, schema migration and observability; environments separate test and production.

## Initial entities (conceptual)
Organisation, User, Membership, Role, Permission/Policy, ChannelIdentity, Conversation, Customer, ModuleDefinition, ModuleVersion, FieldDefinition, DynamicRecord, RecordRelationship, OperationProposal, Approval, Execution, AuditEvent, UsageEvent. Later: Order, OrderLine, Invoice, InvoiceLine, PaymentRecord, Expense, Employee, Document, ImportBatch. Exact schemas need design review.
