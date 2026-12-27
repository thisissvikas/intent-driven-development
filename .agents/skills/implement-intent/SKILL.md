---
name: implement-intent
description: Implement a human-approved specification using project memory and existing engineering constraints. Use after approval is established and the task is to change application code.
---

# Implement an approved intent

**Inputs** · The intent path or ID and approval reference, such as a merged specification PR or the explicit local example for a replay.

1. Read `AGENTS.md`, the approved intent revision, `memory/` and the relevant conventional tests. Verify the approval reference and identify which requirements and invariants apply. Stop if the specification is unapproved or conflicts with an existing guarantee.
2. Implement the approved behaviour through the normal entry points. Preserve pre-existing guarantees and add conventional tests for the new implementation where appropriate.
3. Run the project's conventional test command. Record the design decisions, observed test outcomes and any unresolved requirement questions.
4. Hand the implementation diff to independent verification. If an approved criterion or check needs revision, propose that change separately for human review.

**Restrictions** · Preserve the approved text, invariants, verification definitions and approval evidence. Conventional tests establish implementation feedback. Independent verification has its own checks and review.

**Completion** · Application and conventional-test changes are reviewable, and the handoff identifies the exact approved specification and implementation revision.

**Example** · “Use `$implement-intent` for the approved account export specification at the base commit. Run the conventional tests and record the implementation decisions.”
