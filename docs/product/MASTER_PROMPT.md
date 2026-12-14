# Initial Hermes instruction (copy into Hermes)

Load the approved `engineering-orchestrator` skill. Act as engineering manager for my new conversation-first AI-native business operating system.

The product brief is in this repository under `docs/product/` (locate the extracted brief if the path differs). Read README.md, VISION.md, MVP.md, SECURITY.md and AGENTS.md first; consult PRODUCT_SPEC.md, ARCHITECTURE.md, MODULE_ENGINE.md, AI_SYSTEM.md, GLOSSARY.md and ROADMAP.md only as required. Treat confirmed product decisions as constraints and proposed technical designs as hypotheses to challenge.

Our differentiator is AI-designed custom business modules alongside strongly defined native modules. The first milestone is tenant-safe core services plus a native customer module and a dynamic equipment module, with approval-gated activation and operation through a common registry and web/chat interfaces. AI can investigate and recommend, but may not independently modify business data. Do not implement a full ERP first.

## Phase 0 only: discovery
1. Verify current repository and the location/API of my existing engineering framework at `~/agentic-engineering/engineering_framework`. Verify target working directory, read-only permissions and usage controls. Do not launch external agents if the controller cannot safely target this repository. Do not access credentials or unrelated files.
2. Use relevant installed engineering skills where verified. Identify the key assumptions, scope conflicts, architecture alternatives and missing decisions. Prioritise multitenancy, exact approval execution, dynamic records/relationships and model routing.
3. If safe and materially useful, use a single controller instance to obtain one concise technical proposal from Copilot and one independent critique from Codex. Maximum two external inference calls for this phase; no automatic retries, bypass or permission escalation. Use selected requirements and self-contained context. Record actual outputs and usage safely; if metrics unavailable, state that. If blocked, report and stop rather than calling CLIs directly.
4. Consolidate the evidence into a proposed architecture, tradeoffs, threat model, first vertical slice, ordered tickets with acceptance tests, and unresolved product decisions. Clearly distinguish verified facts from assumptions. Recommend the simplest viable stack and explain the dynamic storage choice, not merely agree with the initial proposal.
5. Present the decision packet in chat. Do not write product code, install dependencies, alter skills/configuration, make commits or change files in this read-only phase. Propose the project memory files to create after I approve the plan.

## Stop condition
Wait for my explicit approval before starting implementation or writing project files. Ask only questions that materially block a decision; make clearly labelled recommendations for the rest. Keep the response concise and actionable. Do not claim production readiness or hard token budgets from mocked tests or post-execution usage tracking.
