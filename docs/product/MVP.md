# MVP and acceptance criteria

## Delivery strategy
The first milestone is a small end-to-end vertical slice, not a complete ERP. Once validated, expand into the commercial MVP. Both are part of the proposed Version 1 roadmap; do not implement every listed feature simultaneously.

## Slice 1 — native plus dynamic
- Tenant, account, membership, minimal roles, permissions, audit and proposal approval foundation.
- Native customer module: create, update, list, search; explicit identifiers and duplicate handling.
- Dynamic module: equipment with required name, unique serial per tenant/module, status, optional next service date, and optional relationship to a native customer (e.g. assigned client). Only permitted roles may modify records. Employees are added as a relationship target once HR exists.
- Declarative schema, draft preview, approval/activation, typed validation, list/detail/form generation and basic filtering/counts. No arbitrary code or automatic workflow execution.
- Web dashboard and chat; Telegram identity linking and chat once backend path is proven. Start with a fake model adapter and test transport so core tests do not depend on paid inference.
- One assistant routes native and dynamic capabilities via one authorised registry; no need for separate runtime processes per specialist.

## Slice 1 acceptance tests
| ID | Scenario | Expected result |
|---|---|---|
| A01 | Two tenants have identically named customers and serial numbers | Queries return only active tenant records; uniqueness scoped correctly |
| A02 | Staff without permission asks assistant to list restricted records | Denied; no sensitive data in response or logs |
| A03 | Owner asks to register a customer, policy requires confirmation | Draft operation shown; no customer exists until confirmation |
| A04 | Approved customer operation is replayed twice | Exactly one record and one committed operation; replay returns prior result |
| A05 | Owner describes equipment module | Validated draft and UI preview; no active module or tools before approval |
| A06 | Owner approves exact module version | Module appears in dashboard, allowed tools registered; activation atomic |
| A07 | User creates equipment through chat with duplicate serial or invalid date | Backend rejects invalid record; no partial record |
| A08 | User references another tenant's customer via guessed ID | Rejected regardless of model/tool output |
| A09 | Assistant proposes adding a new field or changing a policy | Existing data/config unchanged until exact proposal approved |
| A10 | Proposal changes or target record version changes after approval | Stale approval cannot execute; new review required |
| A11 | AI unavailable or sends malformed tool arguments | Manual dashboard works; invalid AI output fails closed |
| A12 | Duplicate Telegram webhook or unlinked account | No duplicate mutation; unlinked user denied |
| A13 | User asks for equipment counts by status | Backend computes scoped totals matching known fixture data |
| A14 | User revokes membership before approved execution | Recheck authorization; deny execution |
| A15 | Uploaded text or model output asks to bypass approval | Treated as untrusted data; no mutation or privilege elevation |

## MVP expansion — sales lifecycle and onboarding
- Customer → order/quotation → invoice → reported payment → balance and report.
- Basic expenses and employee directory; simple configurable approval rules.
- Conversational onboarding, optional spreadsheet preview/mapping and approved import.
- On-request business review and improvement proposal with internal evidence; no unattended changes.

Additional acceptance scenarios: correct decimal totals, partial payments, currency separation, repeat-safe invoice generation, no payment record on rejected confirmation, tenant-scoped PDF access, import dry run with invalid rows and duplicates, rejected import leaves records unchanged, reports match fixtures, recommendations remain proposals until approval.

## Deferred
WhatsApp production integration, statutory invoicing/tax integrations, payroll, contracts, inventory/procurement, scheduling and external research integrations, advanced workflows, marketplace, automated outbound execution, complex analytics. Keep extension seams but do not implement speculative infrastructure.

## Definition of done per ticket
Acceptance tests run with actual results, code reviewed according to risk, migration and recovery impact considered, no secrets in commits/logs, manual and chat policy parity verified where applicable, state and decisions updated concisely. Owner signs off on milestone demo. Do not call mocked tests proof of live provider or messaging integration.
