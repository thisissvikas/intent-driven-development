# System

This local FastAPI service simulates INR payments for the IDD walkthrough. All amounts are
integer paise. There is no connection to a payment network.

```mermaid
flowchart LR
    Client --> API["FastAPI routes"]
    API --> Service["Payment service"]
    Service --> Store["In-memory payment records"]
    Service --> Provider["Simulated provider"]
    Provider --> Ledger["Independent charge ledger"]
```

| API | Contract |
| --- | --- |
| `POST /payments` | Accepts `merchant_id`, `idempotency_key` and a positive integer `amount_minor`. Returns 201 and the payment view. Reusing the same merchant/key with a different amount returns 409. |
| `GET /payments/{payment_id}` | Returns the payment view or 404. |
| `GET /payments/{payment_id}/attempts` | Returns ordered, one-based provider attempt summaries or 404. |
| `GET /merchants/{merchant_id}/retry-policy` | Returns the effective `retry_limit` and its `source` (`default` or `override`). |
| `PUT /merchants/{merchant_id}/retry-policy` | Sets an integer `retry_limit` from 0 to 3 and returns the policy. Invalid values return 422. |
| `DELETE /merchants/{merchant_id}/retry-policy` | Removes the override. Returns 204 with an empty body, including on repeat requests. |

A short repository lock reserves an ID per merchant/key. A per-payment lock serialises
processing and reads for that logical payment. The service uses its internal payment ID as
the provider key. The provider atomically records one charge per key and replays success for
a committed key with the same amount, including after a lost response. Its ledger is separate
from payment state. Retries are synchronous and use that same key on every attempt. The retry policy lives in
the payment service and uses an injected sleeper in verification. See [IDD-001](../intents/001-payment-retries.md).

Merchant configuration is in memory. Reservation takes a snapshot of the current policy under
the repository lock so concurrent configuration changes cannot affect an in-flight payment.
See [IDD-002](../intents/002-configurable-retries.md).
Policy reads and resets use that same lock. After a reset, new payments for that merchant
inherit the default. See [IDD-003](../intents/003-retry-policy-reset.md).

The guarantee applies to one process and provider instance. Restarts lose state. Clients must
retain their original keys. Real money movement would need durable identity, authentication,
reconciliation, and provider retention guarantees.
