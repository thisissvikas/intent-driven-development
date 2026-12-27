---
name: verify-intent
description: Independently verify an implementation against approved intent and invariants, generate evidence, and perform advisory qualitative review. Use before implementation review or to investigate discrepancies.
---

# Verify intent

**Inputs** · The approved intent ID and revision, the implementation revision, and available conventional and independent test commands.

1. Read the approved specification, `memory/` at the approved revision and `verification/evaluation_rubric.md`. Treat the candidate code and proposed memory as artifacts to assess.
2. Check the candidate revision and the required verification mappings. Use approved independent checks from the base revision where available. Run conventional tests, regressions, invariants and acceptance checks. In this repository, run `make verify INTENT=IDD-NNN`.
3. Inspect the Markdown and JSON evidence. Keep missing, skipped and inconclusive checks visible. Report what was observed through the API, external test doubles or other independent measurements.
4. Apply the shared rubric using the configured evaluator or agent inspection. Label the source of qualitative findings and distinguish proven failures, potential risks and assumptions. Compare proposed memory with the verified change.
5. Deliver the evidence paths, evaluated revision, failed or missing criteria, and the human review points. A failed required check blocks the recommendation. GitHub Actions performs reviewer-facing verification separately.

**Restrictions** · Keep approved verification logic intact. Never infer that a test passed or that an unavailable evaluator completed.

**Completion** · A reviewer can trace each reported outcome to the approved criterion and execution evidence.

**Example** · “Use `$verify-intent` to assess IDD-001. Explain any difference between the reported status and the provider's actual charge ledger.”
