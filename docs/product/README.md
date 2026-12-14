# AI-native business operating system — engineering handoff

Version 0.1 | Product discovery baseline | Working title; no brand selected

This package captures the product owner's agreed direction and a proposed implementation plan. Product commitments are identified in VISION.md; technical choices are hypotheses to review, not orders to implement blindly.

## Start here
1. Extract this folder into a new, dedicated product repository (not into the engineering framework repository). Keep it as `docs/product/` or another clearly named location.
2. Launch Hermes from that product repository. Use the text of MASTER_PROMPT.md as the first instruction. The existing framework is expected under `~/agentic-engineering/engineering_framework`; verify the actual location and whether its controller supports a separate target working directory.
3. Review VISION.md, MVP.md and AGENTS.md first. Read other files only when relevant to the current planning decision.
4. Approve discovery decisions and the first implementation ticket before allowing writes. Use a disposable repository or branch to validate write-enabled agent execution first.

## Document map
- VISION.md — product commitments and exclusions
- PRODUCT_SPEC.md — user journeys, functional and non-functional requirements
- MVP.md — incremental scope and executable acceptance scenarios
- ARCHITECTURE.md — proposed boundaries and technical decisions to investigate
- MODULE_ENGINE.md — declarative module design and evolution
- AI_SYSTEM.md — conversation handling, specialist routing and resource discipline
- SECURITY.md — identity, isolation, approval and audit invariants
- GLOSSARY.md — common vocabulary
- ROADMAP.md — gated delivery sequence
- AGENTS.md — operating contract for the development agents
- MASTER_PROMPT.md — first Hermes instruction

During discovery, maintain concise SPEC.md, STATE.md, DECISIONS.md, TASKS.md and HANDOFF.md using the existing framework's templates. Do not duplicate this baseline into each file. Store usage logs separately from application data and exclude sensitive prompts and credentials.
