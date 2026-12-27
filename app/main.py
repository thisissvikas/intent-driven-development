from collections.abc import Callable
from time import sleep
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Response

from app.payment_provider import SimulatedProvider
from app.payment_service import (
    Attempt,
    EffectiveRetryPolicy,
    PaymentConflict,
    PaymentRequest,
    PaymentService,
    PaymentView,
    RetryPolicy,
)

MerchantID = Annotated[str, Path(min_length=1, max_length=80)]


def create_app(
    provider: SimulatedProvider | None = None, sleeper: Callable[[float], None] = sleep
) -> FastAPI:
    app = FastAPI(title="IDD simulated payments")
    service = PaymentService(provider if provider is not None else SimulatedProvider(), sleeper)

    @app.post("/payments", status_code=201)
    def submit(payment: PaymentRequest) -> PaymentView:
        try:
            return service.submit(payment)
        except PaymentConflict:
            raise HTTPException(
                409, "Idempotency key already used for a different amount"
            ) from None

    @app.get("/payments/{payment_id}")
    def get(payment_id: str) -> PaymentView:
        try:
            return service.get(payment_id)
        except KeyError:
            raise HTTPException(404, "Payment not found") from None

    @app.get("/payments/{payment_id}/attempts")
    def attempts(payment_id: str) -> list[Attempt]:
        try:
            return service.attempts(payment_id)
        except KeyError:
            raise HTTPException(404, "Payment not found") from None

    @app.get("/merchants/{merchant_id}/retry-policy")
    def get_retry_policy(merchant_id: MerchantID) -> EffectiveRetryPolicy:
        return service.get_retry_policy(merchant_id)

    @app.put("/merchants/{merchant_id}/retry-policy")
    def set_retry_policy(policy: RetryPolicy, merchant_id: MerchantID) -> RetryPolicy:
        service.configure_retries(merchant_id, policy)
        return policy

    @app.delete("/merchants/{merchant_id}/retry-policy", status_code=204, response_class=Response)
    def reset_retry_policy(merchant_id: MerchantID) -> None:
        service.reset_retries(merchant_id)

    return app


app = create_app()
