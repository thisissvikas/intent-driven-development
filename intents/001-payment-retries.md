---
id: IDD-001
title: Automatic payment retries
approval: example
depends_on: []
preserves: [INV-001, INV-002, INV-003]
changes:
  - Retry transient failures and ambiguous lost responses up to three times.
  - Wait 1, 2 and 4 seconds before successive retries and stop at the first success.
  - Preserve logical payment identity, including concurrent submission and provider replay.
criteria:
  - id: AC-001
    title: A maximum of three retries is permitted
    tests: [verification/test_acceptance.py::test_exhaustion]
  - id: AC-002
    title: Exponential backoff is respected
    tests: [verification/test_acceptance.py::test_backoff]
  - id: AC-003
    title: Only eligible transient failures are retried
    tests:
      - verification/test_acceptance.py::test_transient_recovery
      - verification/test_invariants.py::test_permanent_failure_is_terminal
  - id: AC-004
    title: Existing successful payment behaviour remains unchanged
    tests: [verification/test_regression.py::test_success_contract]
  - id: AC-005
    title: Duplicate charges are prevented after ambiguous responses and concurrent requests
    critical: true
    tests:
      - verification/test_acceptance.py::test_charge_survives_lost_response
      - verification/test_invariants.py::test_concurrent_submissions
---

# IDD-001 — Automatic payment retries

## Original human intent

> Introduce automatic retries for failed payments, with a maximum of three retries using exponential backoff. Retry only transient failures and ensure that a customer can never be charged twice for the same transaction.

## Motivation and baseline

Recover payments from temporary provider failures without asking customers to resubmit.
The baseline makes one attempt and reports uncertain outcomes as `unknown`. INV-001,
INV-002 and INV-003 apply throughout.

## Specified behaviour

Three retries means one initial attempt and up to three additional attempts. Wait 1, 2 and
4 seconds before those retries. Stop after a success or permanent decline. A transient
failure is a temporary failure known to have produced no charge. A lost response can conceal
a committed charge and is eligible for retry under the **same** provider key. A permanent
decline is terminal. Exhausted known transient failures produce `failed`. If a charge
remains unresolved after a lost response, report `unknown`.

The merchant and client key still identify one logical payment. The provider commits at most
once per internal payment key and replays success for the same amount even if the first
response was lost. Concurrent submissions in one process share the payment and result.
Provider retention must cover the entire retry window.

## Non-goals

Keep the existing API, single process, in-memory repository and synchronous execution.
Exclude durable retries, background jobs, jitter, merchant configuration and production use.

## Implementation and verification plan

Keep the existing reservation and per-payment lock. Add the bounded retry loop and use the
same key for every provider call. Inject sleep in tests and record the delays. Review AC-001
through AC-005 and their mapped checks independently. Read the provider ledger for the
lost-response case and verify the replay and concurrency contracts through the API.

## Expected memory changes

Update the request flow and provider assumptions in system memory, the retry and terminal
statuses in behaviour memory, and INV-001's verification map with the lost-response case.

## Approval

Pre-approved example for local replay. For a real change, merge a separately reviewed
specification PR before implementation. The GitHub base revision is the evaluation reference.
