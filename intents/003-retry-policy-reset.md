---
id: IDD-003
title: Inspect and reset merchant retry overrides
approval: specification-pr
depends_on: [IDD-002]
preserves: [INV-001, INV-002, INV-003]
changes:
  - Show the effective retry limit and whether it comes from the default or a merchant override.
  - Allow a merchant to remove its override and inherit the default for newly reserved payments.
  - Keep other merchants' policies and previously reserved payments intact.
criteria:
  - id: AC-013
    title: Merchants can read the effective retry limit and its source
    tests: [verification/test_retry_policy_reset.py::test_effective_policy_distinguishes_default_and_override]
  - id: AC-014
    title: An idempotent reset restores the default retry policy for new payments
    tests: [verification/test_retry_policy_reset.py::test_repeatable_reset_restores_default_for_new_payments]
  - id: AC-015
    title: Reset preserves other merchants' retry policies
    tests: [verification/test_retry_policy_reset.py::test_reset_is_scoped_to_one_merchant]
  - id: AC-016
    title: A reset preserves the retry limit of a payment already in flight
    tests: [verification/test_retry_policy_reset.py::test_reset_preserves_in_flight_policy]
  - id: AC-017
    title: Resubmitting a payment after reset and a lost response cannot charge again
    critical: true
    tests: [verification/test_retry_policy_reset.py::test_reset_preserves_ambiguous_payment_replay]
---

# IDD-003 — Inspect and reset merchant retry overrides

## Original human intent

> Merchants should be able to see whether they are using the default retry policy or their own override, and return to the default when they no longer need the override. Payments already started should keep the policy they started with.

This wording is proposed for the repository owner's approval in the specification PR.

## Existing behaviour and motivation

[IDD-002](002-configurable-retries.md) established a per-merchant override of zero to three
retries, with a default of three. A caller can set an explicit value through `PUT`. A merchant
that wants to return to the default needs a way to remove the override and verify that the
effective limit is inherited. Setting an explicit limit of three still represents an override.

## Specified behaviour

- `GET /merchants/{merchant_id}/retry-policy` returns 200 with `retry_limit` and `source`.
  `source` is `default` for an inherited limit and `override` for a stored value, including
  zero and an explicit three. A merchant without a stored override gets the effective default.
- `DELETE /merchants/{merchant_id}/retry-policy` removes that merchant's override and returns
  204 with an empty body. Repeating the request, or resetting a merchant that already inherits
  the default, returns the same result. The following read reports the inherited policy.
- `PUT` keeps its existing validation, status and response shape. All three routes use the
  same merchant identifier rules.
- Payments reserved after a reset inherit the default of three retries and the existing 1, 2
  and 4 second backoff. Payments reserved before the reset retain their original retry limit,
  including during backoff. Repeated submissions retain the payment ID, outcome and attempt
  history. A payment left `unknown` by a lost response stays `unknown` on replay after reset.

## Non-goals and assumptions

This change uses the existing single-process, in-memory policy store. It excludes changes
to the system default, merchant provisioning, access controls and payment reconciliation.

## Implementation and verification plan

Read and remove overrides under the same lock used to reserve new payments. Exercise the API
with the simulated provider. Verify the difference between setting three and inheriting three,
repeated resets, merchant isolation, and a reset during backoff. Inspect the provider ledger
and payment attempts after replaying a charged payment whose response was lost. Rerun the
IDD-001 and IDD-002 acceptance checks as regressions and preserve INV-001 through INV-003.

After successful validation, record the new endpoints in system memory and add the reset
semantics to behaviour memory. Link the new replay scenario to the charge and replay invariants.

## Approval

The specification PR records the owner's approval of this intent, its acceptance criteria and
its checks. The merged specification commit is the base for implementation and CI review.
