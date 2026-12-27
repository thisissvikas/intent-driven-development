## IDD-001 — Automatic payment retries

**BLOCKED**

Evaluated revision `uncommitted snapshot` · 2026-12-27T09:30:43.014565Z · 1.134s
Snapshot `5819f52a69d6a5e3b313947af1c6a6dee8f413db35a002e7259b9d91ea635867`.

Approved specification `intents/001-payment-retries.md` (pre-approved local example).

### Original intent

> Introduce automatic retries for failed payments, with a maximum of three retries using exponential backoff. Retry only transient failures and ensure that a customer can never be charged twice for the same transaction.

### Expected behavioural changes

- Retry transient failures and ambiguous lost responses up to three times.
- Wait 1, 2 and 4 seconds before successive retries and stop at the first success.
- Preserve logical payment identity, including concurrent submission and provider replay.

### Quantitative verification

| Metric | Result |
| --- | --- |
| Conventional tests | PASSED |
| Regression tests | PASSED |
| Independent suite | FAILED |
| Verification coverage | 5/5 (100%) |
| Intent alignment | 4/5 (80%) |
| Critical invariant violations | 1 |
| Metadata validation | PASSED |

| Criterion | State |
| --- | --- |
| AC-001 · A maximum of three retries is permitted | PASSED |
| AC-002 · Exponential backoff is respected | PASSED |
| AC-003 · Only eligible transient failures are retried | PASSED |
| AC-004 · Existing successful payment behaviour remains unchanged | PASSED |
| AC-005 · Duplicate charges are prevented after ambiguous responses and concurrent requests | FAILED |

**Violated guarantees** INV-001

### Evidence

- Units · 6 passed · pytest exit 0 · 0.358s
- Regression · 6 passed · pytest exit 0 · 0.375s
- Independent · 1 failed, 3 passed · pytest exit 1 · 0.374s
- `verification/test_invariants.py::test_completed_payment_replay` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.
- `verification/test_invariants.py::test_concurrent_submissions` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.
- `verification/test_acceptance.py::test_charge_survives_lost_response` · Expected 1 charge(s) totaling 100,000 paise. Observed 2 charge(s) totaling 200,000 paise.

| Mapped scenario | State |
| --- | --- |
| `verification/test_invariants.py::test_completed_payment_replay` | PASSED |
| `verification/test_invariants.py::test_concurrent_submissions` | PASSED |
| `verification/test_invariants.py::test_permanent_failure_is_terminal` | PASSED |
| `verification/test_regression.py::test_conflicting_amount` | PASSED |
| `verification/test_regression.py::test_payment_keys_are_merchant_scoped` | PASSED |
| `verification/test_regression.py::test_success_contract` | PASSED |
| `verification/test_acceptance.py::test_backoff` | PASSED |
| `verification/test_acceptance.py::test_charge_survives_lost_response` | FAILED |
| `verification/test_acceptance.py::test_exhaustion` | PASSED |
| `verification/test_acceptance.py::test_transient_recovery` | PASSED |

The companion `evidence.json` contains per-test outcomes. Local runs also retain pytest XML.

### Qualitative assessment

**NOT CONFIGURED**

### Proposed project memory

- `memory/system.md`
- `memory/behaviour.md`
- `memory/invariants.md`

### Reviewer focus

Inspect failed or missing scenarios, provider assumptions, and the proposed memory diff. Eligibility requires human review. Intent alignment measures the approved criteria shown here.
