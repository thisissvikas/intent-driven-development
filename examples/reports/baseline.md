## BASELINE — Original payment behaviour

**ELIGIBLE FOR HUMAN REVIEW**

Evaluated revision `uncommitted snapshot` · 2026-12-27T09:30:41.706359Z · 1.152s
Snapshot `698d2dfc0d0007fdb5b4f307e323445b0647bc28e6a3373aaaca3288ae4f3027`.

### Quantitative verification

| Metric | Result |
| --- | --- |
| Conventional tests | PASSED |
| Regression tests | PASSED |
| Independent suite | PASSED |
| Verification coverage | N/A (0/0) |
| Intent alignment | N/A (0/0) |
| Critical invariant violations | 0 |
| Metadata validation | PASSED |

### Evidence

- Units · 5 passed · pytest exit 0 · 0.407s
- Regression · 6 passed · pytest exit 0 · 0.377s
- Independent · 2 passed · pytest exit 0 · 0.341s
- `verification/test_invariants.py::test_completed_payment_replay` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.
- `verification/test_invariants.py::test_concurrent_submissions` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.
- `verification/test_baseline.py::test_baseline_lost_response_stays_unknown` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.

| Mapped scenario | State |
| --- | --- |
| `verification/test_invariants.py::test_completed_payment_replay` | PASSED |
| `verification/test_invariants.py::test_concurrent_submissions` | PASSED |
| `verification/test_invariants.py::test_permanent_failure_is_terminal` | PASSED |
| `verification/test_regression.py::test_conflicting_amount` | PASSED |
| `verification/test_regression.py::test_payment_keys_are_merchant_scoped` | PASSED |
| `verification/test_regression.py::test_success_contract` | PASSED |
| `verification/test_baseline.py::test_baseline_lost_response_stays_unknown` | PASSED |
| `verification/test_baseline.py::test_baseline_transient_has_no_retry` | PASSED |

The companion `evidence.json` contains per-test outcomes. Local runs also retain pytest XML.

### Qualitative assessment

**NOT CONFIGURED**

### Proposed project memory

No memory paths recorded. Compare the approved and proposed memory during review.

### Reviewer focus

Inspect failed or missing scenarios, provider assumptions, and the proposed memory diff. Eligibility requires human review. Intent alignment measures the approved criteria shown here.
