---
invariants:
  - id: INV-001
    critical: true
    tests:
      - verification/test_invariants.py::test_concurrent_submissions
      - verification/test_acceptance.py::test_charge_survives_lost_response
      - verification/test_merchant_retries.py::test_configured_lost_response
      - verification/test_retry_policy_reset.py::test_reset_preserves_ambiguous_payment_replay
    intents: [IDD-001, IDD-002, IDD-003]
  - id: INV-002
    critical: true
    tests:
      - verification/test_invariants.py::test_completed_payment_replay
    intents: [IDD-003]
  - id: INV-003
    critical: true
    tests:
      - verification/test_invariants.py::test_permanent_failure_is_terminal
    intents: []
---

# Invariants

| ID | Guarantee | Rationale | Criticality | Origin |
| --- | --- | --- | --- | --- |
| INV-001 | One logical payment yields at most one simulated charge within the documented process scope. | Avoid overcharging after concurrent submissions or uncertain responses. | Critical | Baseline, [IDD-001](../intents/001-payment-retries.md), [IDD-002](../intents/002-configurable-retries.md), [IDD-003](../intents/003-retry-policy-reset.md) |
| INV-002 | Resubmitting a completed payment does not charge again. | Clients can safely replay submissions. | Critical | Baseline, [IDD-003](../intents/003-retry-policy-reset.md) |
| INV-003 | Permanent failures are never automatically retried. | Repeating a decline cannot resolve the underlying rejection. | Critical | Baseline |

The executable mappings in front matter are maintained with the approved guarantees. The
[reset-after-lost-response check](../verification/test_retry_policy_reset.py) supplies
provider-ledger evidence for INV-001 and checks the payment and attempt-history replay
described by INV-002.
