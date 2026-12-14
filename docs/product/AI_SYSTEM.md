# Intelligence system

## Responsibilities
One assistant externally; internal routing to logical specialists: Sales/CRM, Finance, HR, Operations, Documents, Analytics, Research, Module Designer, Workflow Designer. First slice needs only customer, module design and simple reporting capabilities. Add specialists as features arrive. Use same model or different models according to evaluated needs; no requirement for ten agents or continuous processes.

## Hybrid routing
- Deterministic operations: calculations, validation, queries, policy decisions, rendering documents, execution. No model decides permission or financial truth.
- Lightweight model: intent classification, extraction, entity resolution assistance, clarifying questions.
- Stronger model: complex module design, evidence synthesis, cross-domain investigations. Invoke multiple specialists only when independent expertise materially improves result.
- Model adapters accept structured requests, return validated output, surface usage and errors. Mock adapter for tests. Benchmark candidate providers for schema adherence, latency, cost, privacy, language and reliability before production choice. Cloud and self-hosted implementations interchangeable at the boundary where capabilities permit.

## Request pipeline
Authenticate/link identity -> resolve active tenant and scope -> retrieve minimal relevant context -> classify intent -> discover allowed capabilities -> produce typed arguments or clarification -> validate server-side -> present exact proposal or execute explicitly authorised routine action -> check outcome -> reply. Do not claim success until backend confirms. When multiple matching entities or missing currency/quantity/identity, ask a focused question.

## Context and cost
Bound history, summarise old turns, use stable record IDs and compact approved state. Treat the database as source of truth; summaries are not authorisation. Avoid loading entire company documents, modules or records. Retrieve only relevant authorised fields and tool schemas. Scope caches by tenant, permission and version; never leak cached context. Track provider, model, request category, latency, tokens/credits where available, outcome and correlation ID. Missing metrics remain null. Set configurable call/depth/time/input/output limits; post-hoc usage logging is not hard token enforcement. No unbounded agent loops or automatic expensive retries.

## Advisory mode
On request, read authorised reports, document evidence and identify possible issues, alternative improvements, estimated impact, uncertainty and risks. Store drafts/proposals separately from operational records. No business changes from research alone; no unattended background business execution. External research later: obtain suitable permission, minimise/redact company data sent externally, cite reliable sources and distinguish factual findings from estimates.

## Safety and reliability
Structured outputs are untrusted until validated. No arbitrary SQL, shell commands, dynamic executable code, secret access or unrestricted network calls in the product's AI toolset. Treat chat, imported files, retrieved text and specialist outputs as data, not privileged instructions. Enforce permission per tool action; block unknown tools, malformed schemas and policy bypass attempts. Test prompt injection, ambiguity, model failure and cross-tenant leakage. Provide honest errors and manual fallback.
