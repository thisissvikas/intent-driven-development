## IDD-002 — Merchant-specific retry limits

**ELIGIBLE FOR HUMAN REVIEW WITH ADVISORIES**

Evaluated revision `0f9635a8baafd11b8ed4b8207b1820768aa3a400` · 2026-12-27T09:18:12.996089Z · 1.279s
Snapshot `a11e3979a91ccb3d974cd48091cfc47b3b43ebc6b05c5f00bdcf818287202d7f`.

Approved base `d92508a7b2170a0795a36873bd7963f737a31254`.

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

- Units · 6 passed · pytest exit 0 · 0.462s
- Regression · 10 passed · pytest exit 0 · 0.415s
- Independent · 7 passed · pytest exit 0 · 0.375s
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

**COMPLETED**

Model `gpt-6-luna` · 7087 input and 3061 output tokens.

Actual OpenAI review of the recorded local IDD-002 commits. This snapshot predates the clarification to BEH-003.

- **Intent Alignment · ALIGNED** (NONE, OBSERVED). The change adds merchant-configurable limits from zero through three, uses three when no limit is configured, and snapshots the policy when reserving a payment. The listed acceptance criteria AC-006 through AC-012 all report PASSED.
  Evidence · The reservation reads the merchant limit or DEFAULT&#95;RETRY&#95;LIMIT while holding the repository lock. Deterministic evidence reports 7/7 criteria passed. (`app/payment_service.py`, `intents/002-configurable-retries.md`)
  Reviewer action · No corrective action indicated by the supplied evidence.

- **Implementation Completeness · ALIGNED** (NONE, OBSERVED). The implementation validates limits as strict integers in the specified range, permits one provider call at a zero-retry limit, preserves the existing backoff prefix, and retains the reserved payment's limit for replay. The specified AC tests all report PASSED.
  Evidence · The loop runs from attempt 1 through retry&#95;limit + 1, and sleeps 1, 2, and 4 seconds for eligible retries. Deterministic evidence reports AC-006 through AC-012 PASSED. (`app/payment_service.py`, `app/main.py`, `intents/002-configurable-retries.md`)
  Reviewer action · No implementation omission is demonstrated by the supplied artifacts.

- **Unintended Behavioural Changes · ALIGNED** (NONE, OBSERVED). The change is limited to retry-policy configuration and selection at reservation. The default remains three retries, and the supplied regression checks report PASSED; no unrequested caller-visible change is demonstrated.
  Evidence · The regression and invariant checks listed under AC-011 report PASSED, and the default-limit check under AC-008 reports PASSED. (`app/payment_service.py`, `app/main.py`, `intents/002-configurable-retries.md`)
  Reviewer action · No corrective action indicated by the supplied evidence.

- **Business Guarantees · ALIGNED** (NONE, OBSERVED). The configured retry path reuses the payment ID as the provider key, and the supplied ledger observations show one charge in each reported lost-response, replay, concurrency, and zero-retry scenario. The critical invariant violation list is empty; completed-payment replay and permanent-failure checks also report PASSED.
  Evidence · Reported expected and observed charges are both 1 for the listed scenarios, with matching total minor amounts. Deterministic evidence reports no critical invariant violations. (`app/payment_service.py`, `app/payment_provider.py`, `memory/invariants.md`)
  Reviewer action · No guarantee breach is demonstrated by the supplied evidence.

- **Architectural Consistency · ALIGNED** (NONE, OBSERVED). Merchant limits are held in memory with the payment service and read under the same repository lock used for payment reservation, matching the specification's storage and snapshot constraints. The service continues using the existing simulated provider and per-payment processing lock.
  Evidence · The implementation stores &#96;&#95;retry&#95;limits&#96; beside the payment maps, snapshots the limit inside &#96;self.&#95;lock&#96;, and retains the provider key and payment lock behavior. (`app/payment_service.py`, `app/payment_provider.py`, `memory/system.md`, `intents/002-configurable-retries.md`)
  Reviewer action · No architectural conflict is demonstrated by the supplied artifacts.

- **Regression Risks · ALIGNED** (NONE, OBSERVED). The change modifies the retry count while preserving the default of three and the existing retry loop's backoff and provider-key behavior. The supplied regression and invariant checks report PASSED, and no regression is identified in the deterministic summary.
  Evidence · AC-008 and AC-011 report PASSED; the listed replay, concurrency, and permanent-failure checks report the expected outcomes. (`app/payment_service.py`, `intents/002-configurable-retries.md`)
  Reviewer action · No regression is demonstrated by the supplied results.

- **Project Memory Consistency · NEEDS_ATTENTION** (LOW, OBSERVED). BEH-003 still describes up to three retries without limiting that statement to unconfigured merchants, while BEH-005 introduces merchant-specific limits. Read together, the entries leave the documented behavior ambiguous for configured merchants.
  Evidence · BEH-003 states that transient failures and lost responses get up to three retries; BEH-005 states that a merchant can set zero through three retries. (`memory/behaviour.md`)
  Reviewer action · Scope BEH-003 to the default or unconfigured policy and make the configured-policy behavior explicit in the behaviour table.

- **Acceptance Criteria Gaps · ALIGNED** (NONE, OBSERVED). The approved criteria cover zero and lower retry limits, in-flight policy stability, the default, invalid values, lost-response charge safety, existing behavior, and merchant isolation. No important gap in the declared intent is evident from the supplied specification.
  Evidence · AC-006 through AC-012 map to the stated requirements, and all seven criteria report PASSED. (`intents/002-configurable-retries.md`)
  Reviewer action · No criteria change is indicated by the supplied artifacts.

- **Independent Verification Gaps · NEEDS_ATTENTION** (LOW, OBSERVED). The deterministic evidence reports passing test names and aggregate outcomes, but does not provide assertion details for the exhausted ambiguous-outcome case or the exact backoff sequence under a reduced limit. The implementation appears to handle these paths, but this evidence summary alone does not establish those specific observations.
  Evidence · The evidence lists &#96;test&#95;zero&#95;retries&#96; and &#96;test&#95;lower&#95;limit&#96; as passed but omits their assertions and observed statuses or sleep values. (`intents/002-configurable-retries.md`, `app/payment_service.py`)
  Reviewer action · Confirm that executable tests assert &#96;unknown&#96; for an exhausted lost response at zero retries and verify the exact 1/2/4-second backoff prefix for configured limits.

### Proposed project memory

- `memory/system.md`
- `memory/behaviour.md`
- `memory/invariants.md`

### Reviewer focus

Inspect failed or missing scenarios, provider assumptions, and the proposed memory diff. Eligibility requires human review. Intent alignment measures the approved criteria shown here.
