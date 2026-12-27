## IDD-002 — Merchant-specific retry limits

**ELIGIBLE FOR HUMAN REVIEW**

Evaluated revision `uncommitted snapshot` · 2026-12-27T09:30:45.570294Z · 1.163s
Snapshot `01cd3b63ee2d5b58bb14b53fda79cd7bcc8fb262e85d73e27122a077f711f083`.

Approved specification `intents/002-configurable-retries.md` (pre-approved local example).

### Original intent

> Allow merchants to configure a retry limit between zero and three while preserving the existing behaviour for merchants without an explicit configuration.

### Expected behavioural changes

- Allow each merchant to configure a limit of zero through three retries.
- Keep the default at three and take the limit when a logical payment is reserved.
- Keep the existing backoff and stable provider key across retries.

### Quantitative verification

| Metric | Result |
| --- | --- |
| Conventional tests | PASSED |
| Regression tests | PASSED |
| Independent suite | PASSED |
| Verification coverage | 7/7 (100%) |
| Intent alignment | 7/7 (100%) |
| Critical invariant violations | 0 |
| Metadata validation | PASSED |

| Criterion | State |
| --- | --- |
| AC-006 · A merchant can disable retries | PASSED |
| AC-007 · A merchant can configure fewer retries | PASSED |
| AC-008 · The default remains three retries | PASSED |
| AC-009 · Invalid retry limits are rejected | PASSED |
| AC-010 · Configured retries cannot duplicate a charge | PASSED |
| AC-011 · Previously approved payment behaviour remains intact | PASSED |
| AC-012 · Merchant policies are isolated | PASSED |

### Evidence

- Units · 6 passed · pytest exit 0 · 0.365s
- Regression · 10 passed · pytest exit 0 · 0.393s
- Independent · 7 passed · pytest exit 0 · 0.377s
- `verification/test_acceptance.py::test_charge_survives_lost_response` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.
- `verification/test_invariants.py::test_completed_payment_replay` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.
- `verification/test_invariants.py::test_concurrent_submissions` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.
- `verification/test_merchant_retries.py::test_configured_lost_response` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.
- `verification/test_merchant_retries.py::test_zero_retries` · Expected 1 charge(s) totaling 100,000 paise. Observed 1 charge(s) totaling 100,000 paise.

| Mapped scenario | State |
| --- | --- |
| `verification/test_acceptance.py::test_backoff` | PASSED |
| `verification/test_acceptance.py::test_charge_survives_lost_response` | PASSED |
| `verification/test_acceptance.py::test_exhaustion` | PASSED |
| `verification/test_acceptance.py::test_transient_recovery` | PASSED |
| `verification/test_invariants.py::test_completed_payment_replay` | PASSED |
| `verification/test_invariants.py::test_concurrent_submissions` | PASSED |
| `verification/test_invariants.py::test_permanent_failure_is_terminal` | PASSED |
| `verification/test_regression.py::test_conflicting_amount` | PASSED |
| `verification/test_regression.py::test_payment_keys_are_merchant_scoped` | PASSED |
| `verification/test_regression.py::test_success_contract` | PASSED |
| `verification/test_merchant_retries.py::test_configured_lost_response` | PASSED |
| `verification/test_merchant_retries.py::test_default_limit` | PASSED |
| `verification/test_merchant_retries.py::test_in_flight_policy_is_stable` | PASSED |
| `verification/test_merchant_retries.py::test_invalid_limits` | PASSED |
| `verification/test_merchant_retries.py::test_lower_limit` | PASSED |
| `verification/test_merchant_retries.py::test_merchant_isolation` | PASSED |
| `verification/test_merchant_retries.py::test_zero_retries` | PASSED |

The companion `evidence.json` contains per-test outcomes. Local runs also retain pytest XML.

### Qualitative assessment

**NOT CONFIGURED**

### Proposed project memory

- `memory/system.md`
- `memory/behaviour.md`
- `memory/invariants.md`

### Reviewer focus

Inspect failed or missing scenarios, provider assumptions, and the proposed memory diff. Eligibility requires human review. Intent alignment measures the approved criteria shown here.
