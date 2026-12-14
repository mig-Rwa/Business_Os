# Product requirements

## Actors
Organisation owner/admin (configures tenant and policies); manager (department-specific approvals and operations); staff (permitted business actions); finance/HR specialists (sensitive domain access); assistant (acts on behalf of an authenticated principal, never an independent privileged identity). A person may belong to multiple organisations; a conversation must have a verified active organisation.

## Requirements by capability
| ID | Requirement | Delivery |
|---|---|---|
| CORE-01 | Register organisation, invite users, manage memberships, roles and permissions | First slice |
| CORE-02 | Tenant-scoped records, currency/timezone configuration, audit history | First slice |
| CRM-01 | Create, view, search and update customers and contacts with duplicate warnings | First slice |
| MOD-01 | Draft custom module definitions from natural language or manual configuration | First slice |
| MOD-02 | Preview generated forms, lists and field validation; approve and activate versioned definitions | First slice |
| MOD-03 | CRUD-like operations on custom records using validated tools, relationships and permissions | First slice |
| APP-01 | Proposal lifecycle, exact-action approvals, rejection and expiry; policy checks for direct requests | First slice |
| CHAT-01 | One assistant in web chat and Telegram; verified identity linking | First slice |
| WEB-01 | Dashboard with native/custom views, manual operations and proposal review | First slice |
| AI-01 | Structured intent parsing, scoped capability discovery, model routing, evidence-backed responses | First slice |
| SALES-01 | Orders and quotations with products/services, line quantities, prices and lifecycle | MVP expansion |
| FIN-01 | PDF invoice generation, unique tenant invoice numbering, payment and expense records, outstanding balances | MVP expansion |
| HR-01 | Basic employee directory with restricted visibility | MVP expansion |
| REPORT-01 | Authorised counts, totals, filters and native/custom reporting, date range and currency labels | First slice basic; MVP expansion |
| ONB-01 | Conversational onboarding with draft configuration and user review | MVP expansion |
| IMPORT-01 | Basic CSV/XLSX preview, mapping, validation, duplicates and separate import approval | MVP expansion |
| INSIGHT-01 | On-request, read-only business analysis with cited internal evidence and proposal generation | MVP expansion |
| CHAN-02 | Official WhatsApp integration once eligibility, policies and cost are verified | Later |
| HR-02 | Employment contract drafts, salary management, leave and jurisdiction-specific payroll | Later |
| FLOW-01 | Configurable approval/workflow designer; no automatic business mutations | Later |
| KNOW-01 | Permission-aware document retrieval, citations and optional external research | Later |
| EXT-01 | Integrations, industry templates, module sharing/marketplace | Later |

## Key user journeys
- Register and configure: owner creates organisation, describes business, previews proposed modules and roles, approves activation; imports only after reviewing mappings and counts. Allow manual setup when AI is unavailable.
- Daily operation: authorised user asks to create a customer/order; assistant resolves identity and missing information, presents the exact operation when required, receives approval, executes through backend and reports verified results/record IDs.
- Custom module: owner asks for equipment tracking, answers clarification questions, sees proposed fields and permissions, previews, approves, activates, adds/searches records and sees them in dashboard. No executable code generated or executed at runtime.
- Advice: owner requests a review; assistant accesses permitted reports and evidence, explains limitations, proposes changes with impact/risk, and waits. Reject/revise/approve are supported. Merely viewing a proposal does not change business records.
- Report: user specifies period and metrics; backend calculates results from authoritative records; assistant explains them without inventing missing data. Support report drill-down subject to permissions.

## Functional rules
- Do not conflate customers, contacts, users and employees; relationships may be explicit.
- Separate order status, invoice status and payment records. A manually reported payment is not a verified bank transaction. Use precise decimals or integer minor units, explicit currency, no floating-point money arithmetic. Do not sum unlike currencies without an approved conversion rule. Tax policy and statutory invoicing depend on jurisdiction; MVP PDF documents are not automatically tax-compliant.
- A document draft is not a posted invoice, signed contract or authorised payroll transaction. Do not send external messages or expose sensitive documents without an applicable approved operation.
- Multi-operation requests must show intended effects, dependencies and any non-atomic external side effects. Use atomic transactions for related database writes when feasible; report partial failure honestly.
- Invoices/payment records require domain-specific correction/reversal rather than silent destructive edits. Avoid hard deletion of sensitive records.
- Manual dashboard operations use the same backend policies and validation as chat.

## Quality requirements
Tenant isolation and permission checks on every query/action including tools, reports, search and attachments. Accessible, responsive web interface with usable error states. Durable state, auditable writes, repeat-safe requests, explicit failure messages, backup/recovery plan and observability. Set measured latency and inference cost targets after benchmark; no fabricated performance promises. Sensitive information minimised in prompts/logs. AI failure must not disable manual operations.
