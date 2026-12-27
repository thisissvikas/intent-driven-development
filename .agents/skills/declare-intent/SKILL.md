---
name: declare-intent
description: Turn a proposed behaviour change into a reviewable specification grounded in project memory. Use before implementation or when checking a request for conflicts with approved guarantees.
---

# Declare intent

**Inputs** · The human request verbatim, the target repository and its current approved memory.

1. Read `AGENTS.md`, `memory/system.md`, `memory/behaviour.md`, `memory/invariants.md` and relevant prior specifications. Note affected behaviour and invariant IDs.
2. Identify ambiguities that would change outcomes, boundaries or guarantees. Ask for decisions when materially different interpretations remain. If a request conflicts with an invariant, cite both provisions and stop for human resolution.
3. Draft an intent in `intents/` using the repository's existing front matter and identifier conventions. Record the request, motivation, current and expected behaviour, assumptions, clarifications, non-goals, and preserved invariants.
4. Specify observable acceptance criteria, their criticality, and scenarios that establish each result independently. Include regression cases and planned memory changes. Identify the implementation plan and the approval reference.
5. Deliver the specification and open decisions for human review. Independent scenarios can be reviewed in the specification PR even while the baseline fails them.

**Completion** · The reader can reproduce every expected outcome from the specification and can identify which decisions require approval. Stop before editing application code or treating the draft as approved.

**Example** · “Use `$declare-intent` to specify a per-customer export limit without changing guarantees for existing customers.”
