# Agent guide

Intent-Driven Development links a human-approved specification to implementation, independent
evidence and reviewed project memory. Start with [system](memory/system.md),
[behaviour](memory/behaviour.md) and [invariants](memory/invariants.md). Use source code and
test results to establish observed behaviour. Surface discrepancies before proposing edits
to approved guarantees.

Use the project skills in `.agents/skills/`. In Codex, invoke one with `$declare-intent`,
`$implement-intent`, `$verify-intent` or `$update-memory`.

1. **Declare.** Capture the original request verbatim, resolve ambiguities and identify
   conflicts. Obtain human approval for the specification and independently reviewed checks.
2. **Implement.** Use the approved snapshot and preserve constraints. Run `make test`.
3. **Verify.** Run `make verify INTENT=IDD-NNN`. Inspect `.idd/review/report.md` and
   `evidence.json`. Use `make review` for optional configured qualitative assessment.
4. **Preserve.** Propose a reviewable memory diff based on actual evidence. Humans review the
   implementation and memory together before merging.

Protect `intents/`, `verification/`, `memory/`, `.agents/` and workflow/toolchain
configuration with human code ownership. Specification and verification changes need
separate review from implementation. The shipped example approvals are for replay.
See the [walkthrough](docs/walkthrough.md) for the human approval boundaries.
