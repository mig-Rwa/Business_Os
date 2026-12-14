# Security, approvals and audit

## Non-negotiable invariants
- No cross-tenant access via identifiers, relationships, files, search, reports, cache, model context or jobs. Resolve tenant from authenticated membership and verify resource scope at every boundary.
- AI never grants itself or a caller permissions. Role/field-level checks are backend decisions, not prompt instructions. Default deny. Revocation must take effect before execution.
- AI-proposed changes always require explicit authorised human approval. No autonomous business mutation or permission escalation. Direct authorised routine instructions may be sufficient only where policy allows and operation is unambiguous; sensitive operations cannot be exempted.
- Drafts/proposals are separate from operational business data. Research/preview cannot activate a module, post a payment or change a record.

## Policy baseline
| Action | Minimum rule |
|---|---|
| Read/report | Authorised scope, field and record permissions |
| Draft/preview | Authorised draft creation; no operational mutation |
| Routine direct customer/order action | Organisation policy may require separate confirmation; explicit instruction required |
| Record payment/expense | Explicit confirmation of amount, currency and target; distinguish reported vs reconciled |
| Module activation/change | Administrator or specifically authorised approver; separate explicit approval |
| AI-suggested improvement | Separate explicit approval, regardless of routine policy |
| Salary, payroll, contracts (later) | Elevated role, additional verification, jurisdiction-specific review |
| Security policy changes | Elevated authorisation; cannot disable platform invariants |
| Sensitive delete/financial transfers | Restricted; out of MVP |

## Proposal lifecycle and concurrency
Proposal includes tenant, actor, origin (direct vs AI recommendation), operation(s) and canonical payload/hash, target and version, impact, required approver role, expiry and status. Approval records identity, scope, timestamp and exact version/hash. States: draft/pending/approved/rejected/expired/executing/executed/failed (or equivalent). Revisions invalidate prior approval. Execute only through domain service, recheck permissions, policy, target version and expiry in the correct transactional boundary; atomically claim execution/idempotency key to prevent duplicate effects. Reject replay or return existing verified result. Use conditional updates/locks and DB constraints as appropriate. Multi-step operations require atomicity or explicit partial-failure recovery. Do not assume external messages are transactional.

## Channels and documents
Link Telegram/WhatsApp identities to existing accounts using short-lived, single-use verified flows. Do not equate a phone number or chat ID with administrator authority. Verify webhook authenticity using provider-supported mechanisms, deduplicate events, prevent replay, avoid group chats for sensitive operations and support unlink/revocation. Require step-up authentication in trusted web UI for sensitive actions. Prefer authenticated document links rather than salary/contract payloads in chat. Check current messaging provider terms, privacy constraints and eligibility before enabling production integrations.

## Data protection
Private storage; scoped downloads and short-lived links; validate file type/size, handle malicious spreadsheet formulas and documents safely, scan as appropriate. Secrets outside repositories and logs. TLS and appropriate encryption at rest; retention/export/deletion policy, backups and tested restores. Limit model inputs to necessary authorised data; review provider processing and retention terms before production. Do not include sensitive data in telemetry. Jurisdiction-specific privacy, tax, labour and recordkeeping requirements are unresolved and must be verified for launch markets.

## Audit
Record actor, tenant, request/correlation ID, channel, operation, policy decision, approval reference, result, timestamp and relevant record/version identifiers. Record changes and failures safely; restrict audit access and protect integrity. Avoid raw prompts, credentials and unnecessary personal data. Usage tracking separate from business financial ledger.

## Test gates
Tenant escape via IDs, search, refs, files and cache; revocation; forged/expired/reused approval; changed proposal; duplicate webhook/concurrent execution; malicious uploaded instructions; invalid tool call; unauthorised role/field access; failed transaction; manual UI policy parity. No production rollout until gates pass and remaining risks accepted by owner.
