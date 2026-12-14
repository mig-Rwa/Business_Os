# Delivery roadmap — gated, not date estimates

| Stage | Deliverable | Gate |
|---|---|---|
| 0 Discovery | Review product scope, architecture alternatives, threat model, first tickets and test plan | Owner approves decisions and scope; no product implementation yet |
| 1 Foundation | Tenant identity, permissions, audit, proposal/approval, deterministic services, test fixtures | Isolation, authorisation, idempotency and stale approval tests |
| 2 Hybrid module proof | Native customer + metadata-driven equipment module, preview/activate, generated web views and scoped records | A01–A11, A13–A15 as applicable, plus native/manual parity |
| 3 Conversation proof | Fake model then one real provider; web chat and Telegram linking/webhook | Live smoke tests, duplicate handling, measured usage; A12 |
| 4 Commercial MVP | Orders, quotations, invoices, reported payments, expenses, employee directory, reports | Sales lifecycle demo, decimal correctness, scope and audit tests |
| 5 Onboarding and advisory | Basic interview, configuration proposals, spreadsheet import preview and approval; on-request internal review | Import validation and proposal-only research tests; end-to-end MVP demo |
| 6 Pilot hardening | Usability, operational security, backups/restore, monitoring, privacy and launch jurisdiction review | Owner accepts pilot risks; no production claims based only on mocks |
| 7 Expansion | WhatsApp after policy verification, inventory, projects, contracts/payroll, workflow proposals, knowledge, integrations and templates | Module-specific compliance, security and product validation |

Prioritise thin slices and measurable customer value. Defer complex workflow builders, general schema migrations, marketplace, full accounting and multi-country payroll until demand is validated. Keep approvals mandatory for AI-suggested changes even as features expand. Research may propose improvements; no unattended business mutations.
