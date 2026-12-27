---
id: IDD-002
title: Merchant-specific retry limits
approval: example
depends_on: [IDD-001]
preserves: [INV-001, INV-002, INV-003]
changes:
  - Allow each merchant to configure a limit of zero through three retries.
  - Keep the default at three and take the limit when a logical payment is reserved.
  - Keep the existing backoff and stable provider key across retries.
criteria:
  - id: AC-006
    title: A merchant can disable retries
    tests: [verification/test_merchant_retries.py::test_zero_retries]
  - id: AC-007
    title: A merchant can configure fewer retries
    tests:
      - verification/test_merchant_retries.py::test_lower_limit
      - verification/test_merchant_retries.py::test_in_flight_policy_is_stable
  - id: AC-008
    title: The default remains three retries
    tests: [verification/test_merchant_retries.py::test_default_limit]
  - id: AC-009
    title: Invalid retry limits are rejected
    tests: [verification/test_merchant_retries.py::test_invalid_limits]
  - id: AC-010
    title: Configured retries cannot duplicate a charge
    critical: true
    tests: [verification/test_merchant_retries.py::test_configured_lost_response]
  - id: AC-011
    title: Previously approved payment behaviour remains intact
    tests:
      - verification/test_regression.py::test_success_contract
      - verification/test_invariants.py::test_completed_payment_replay
      - verification/test_invariants.py::test_permanent_failure_is_terminal
  - id: AC-012
    title: Merchant policies are isolated
    tests: [verification/test_merchant_retries.py::test_merchant_isolation]
---

# IDD-002 — Merchant-specific retry limits

## Original human intent

> Allow merchants to configure a retry limit between zero and three while preserving the existing behaviour for merchants without an explicit configuration.

## Existing behaviour and motivation

[IDD-001](001-payment-retries.md) introduced the initial attempt plus three retries for
transient errors and lost responses. It established the 1, 2 and 4 second backoff and
documented stable provider keys in project memory. Merchants may prefer shorter waits
or no automatic retry. Preserve INV-001, INV-002 and INV-003, including provider-side
deduplication and the original acceptance checks for an unconfigured merchant.

## Specified behaviour

`PUT /merchants/{merchant_id}/retry-policy` accepts a JSON object with an integer
`retry_limit` from zero through three and returns that policy. Reject floats, strings,
booleans, missing limits and out-of-range values with 422. Apply the configured limit
to newly reserved logical payments for that merchant. Keep its initial value across
in-flight retry attempts and repeated submissions. Zero still permits one provider call.
An ambiguous outcome without an available retry is `unknown`. Use the existing backoff
prefix and provider key for every eligible retry.

## Non-goals and assumptions

Configuration is local and in memory. Exclude access controls, persistence, arbitrary
backoff schedules, and reopening previous payments.

## Implementation and verification plan

Store merchant limits next to the payment repository and snapshot the current limit under
the reservation lock. Run AC-006 through AC-012, replay all IDD-001 checks and inspect the
ledger for configured lost responses. Extend system and behaviour memory and add the
configured scenario to INV-001.

## Approval

Pre-approved example for local replay. Follow the separate specification PR process
described in the walkthrough for a real change.
