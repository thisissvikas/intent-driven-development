---
name: update-memory
description: Propose a minimal project memory update from approved intent and actual verification evidence. Use after implementation verification and before human review of the change.
---

# Update project memory

**Inputs** · Approved specification, existing `memory/`, implementation diff and evidence for the same implementation snapshot.

1. Read the approved intent, current memory and verification evidence. Surface discrepancies, failed checks and evidence gaps before updating any approved behaviour.
2. Propose the minimum edits that describe the newly demonstrated behaviour, architectural decisions, API contracts and assumptions. Keep existing identifiers and originating intent references. Add executable mappings for newly demonstrated invariant scenarios.
3. Run the repository's memory and intent validation. In this repository, run `uv run --locked python -m verification.generate_report --validate-only`. Regenerate evidence if the proposed memory changed the verified snapshot.
4. Present the memory diff with the implementation and point to the evidence supporting each behavioural update.

**Restrictions** · Preserve approved guarantees. A failed check is an investigation item and cannot be resolved by editing the approved requirement.

**Completion** · Humans can review each memory change against the evidence before approving implementation and memory together.

**Example** · “Use `$update-memory` after verification to propose the retry policy and provider guarantees for review.”
