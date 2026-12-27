# Approved behaviour

| ID | Behaviour | Origin |
| --- | --- | --- |
| BEH-001 | An accepted charge creates one payment in `succeeded` status. | Baseline |
| BEH-002 | A permanent failure creates a `failed` payment without another attempt. | Baseline |
| BEH-003 | Known transient failures and lost responses are retried up to the merchant's limit (three by default), using the 1, 2 and 4 second backoff sequence up to that limit. Success or a permanent decline ends the loop. Exhausted known failures are `failed`. An unresolved lost response is `unknown`. | [IDD-001](../intents/001-payment-retries.md) |
| BEH-004 | Resubmitting the same merchant, key and amount returns the same payment and attempt history. A different amount returns 409. Keys are scoped to merchants. | Baseline |
| BEH-005 | A merchant can set 0–3 retries for new payments. The default is three. Use the existing backoff prefix and retain the policy on submission replay. | [IDD-002](../intents/002-configurable-retries.md) |

`pending` is internal. The API returns a terminal result from synchronous submission.
The demo has no reconciliation endpoint for `unknown` payments.
