## IDD-001 — Automatic payment retries

**ELIGIBLE FOR HUMAN REVIEW WITH ADVISORIES**

Evaluated revision `uncommitted snapshot` · 2026-12-27T09:30:44.265121Z · 1.099s
Snapshot `db0f9072700615fa795bb913dda4a8e370a534159105ddd0df5b144b34c78f2f`.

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
| Independent suite | PASSED |
| Verification coverage | 5/5 (100%) |
| Intent alignment | 5/5 (100%) |
| Critical invariant violations | 0 |
| Metadata validation | PASSED |

| Criterion | State |
| --- | --- |
| AC-001 · A maximum of three retries is permitted | PASSED |
| AC-002 · Exponential backoff is respected | PASSED |
| AC-003 · Only eligible transient failures are retried | PASSED |
| AC-004 · Existing successful payment behaviour remains unchanged | PASSED |
| AC-005 · Duplicate charges are prevented after ambiguous responses and concurrent requests | PASSED |

### Evidence

- Units · 6 passed · pytest exit 0 · 0.355s
- Regression · 6 passed · pytest exit 0 · 0.366s
- Independent · 4 passed · pytest exit 0 · 0.352s
- `verification/test_invariants.py::test_completed_payment_replay` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.
- `verification/test_invariants.py::test_concurrent_submissions` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.
- `verification/test_acceptance.py::test_charge_survives_lost_response` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.

| Mapped scenario | State |
| --- | --- |
| `verification/test_invariants.py::test_completed_payment_replay` | PASSED |
| `verification/test_invariants.py::test_concurrent_submissions` | PASSED |
| `verification/test_invariants.py::test_permanent_failure_is_terminal` | PASSED |
| `verification/test_regression.py::test_conflicting_amount` | PASSED |
| `verification/test_regression.py::test_payment_keys_are_merchant_scoped` | PASSED |
| `verification/test_regression.py::test_success_contract` | PASSED |
| `verification/test_acceptance.py::test_backoff` | PASSED |
| `verification/test_acceptance.py::test_charge_survives_lost_response` | PASSED |
| `verification/test_acceptance.py::test_exhaustion` | PASSED |
| `verification/test_acceptance.py::test_transient_recovery` | PASSED |

The companion `evidence.json` contains per-test outcomes. Local runs also retain pytest XML.

### Qualitative assessment

**MOCKED EXAMPLE**

Illustrative findings from a mocked response. The deterministic measurements are from the actual corrected replay.

- **Intent Alignment · ALIGNED** (NONE, OBSERVED). The supplied example supports this dimension.
  Evidence · Illustrative fixture based on the sample artifacts.
  Reviewer action · Compare the finding with the approved specification and candidate diff.

- **Implementation Completeness · ALIGNED** (NONE, OBSERVED). The supplied example supports this dimension.
  Evidence · Illustrative fixture based on the sample artifacts.
  Reviewer action · Compare the finding with the approved specification and candidate diff.

- **Unintended Behavioural Changes · ALIGNED** (NONE, OBSERVED). The supplied example supports this dimension.
  Evidence · Illustrative fixture based on the sample artifacts.
  Reviewer action · Compare the finding with the approved specification and candidate diff.

- **Business Guarantees · ALIGNED** (NONE, OBSERVED). The supplied example supports this dimension.
  Evidence · Illustrative fixture based on the sample artifacts.
  Reviewer action · Compare the finding with the approved specification and candidate diff.

- **Architectural Consistency · NEEDS_ATTENTION** (MEDIUM, POTENTIAL_RISK). Synchronous backoff could increase customer-facing request latency when the provider is degraded.
  Evidence · The approved system memory describes synchronous retries. (`memory/system.md`, `app/payment_service.py`)
  Reviewer action · Review the request deadline against the seven seconds of scheduled backoff and provider latency.

- **Regression Risks · ALIGNED** (NONE, OBSERVED). The supplied example supports this dimension.
  Evidence · Illustrative fixture based on the sample artifacts.
  Reviewer action · Compare the finding with the approved specification and candidate diff.

- **Project Memory Consistency · ALIGNED** (NONE, OBSERVED). The supplied example supports this dimension.
  Evidence · Illustrative fixture based on the sample artifacts.
  Reviewer action · Compare the finding with the approved specification and candidate diff.

- **Acceptance Criteria Gaps · ALIGNED** (NONE, OBSERVED). The supplied example supports this dimension.
  Evidence · Illustrative fixture based on the sample artifacts.
  Reviewer action · Compare the finding with the approved specification and candidate diff.

- **Independent Verification Gaps · ALIGNED** (NONE, OBSERVED). The supplied example supports this dimension.
  Evidence · Illustrative fixture based on the sample artifacts.
  Reviewer action · Compare the finding with the approved specification and candidate diff.

### Proposed project memory

- `memory/system.md`
- `memory/behaviour.md`
- `memory/invariants.md`

### Reviewer focus

Inspect failed or missing scenarios, provider assumptions, and the proposed memory diff. Eligibility requires human review. Intent alignment measures the approved criteria shown here.
