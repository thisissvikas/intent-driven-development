from collections.abc import Callable
from dataclasses import dataclass, field
from threading import Lock
from time import sleep
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from app.payment_provider import Outcome, SimulatedProvider

DEFAULT_RETRY_LIMIT = 3

PaymentStatus = Literal["pending", "succeeded", "failed", "unknown"]


class PaymentRequest(BaseModel):
    merchant_id: str = Field(min_length=1, max_length=80)
    idempotency_key: str = Field(min_length=1, max_length=80)
    amount_minor: int = Field(gt=0, strict=True)


class RetryPolicy(BaseModel):
    retry_limit: int = Field(ge=0, le=3, strict=True)


class EffectiveRetryPolicy(RetryPolicy):
    source: Literal["default", "override"]


class PaymentView(BaseModel):
    id: str
    merchant_id: str
    amount_minor: int
    status: PaymentStatus


class Attempt(BaseModel):
    number: int
    outcome: Outcome


@dataclass
class Payment:
    request: PaymentRequest
    retry_limit: int
    id: str = field(default_factory=lambda: str(uuid4()))
    status: PaymentStatus = "pending"
    attempts: list[Attempt] = field(default_factory=list)
    lock: Lock = field(default_factory=Lock)

    def view(self) -> PaymentView:
        return PaymentView(
            id=self.id,
            merchant_id=self.request.merchant_id,
            amount_minor=self.request.amount_minor,
            status=self.status,
        )


class PaymentConflict(Exception):
    pass


class PaymentService:
    def __init__(
        self, provider: SimulatedProvider, sleeper: Callable[[float], None] = sleep
    ) -> None:
        self.provider = provider
        self._sleep = sleeper
        self._by_key: dict[tuple[str, str], Payment] = {}
        self._by_id: dict[str, Payment] = {}
        self._retry_limits: dict[str, int] = {}
        self._lock = Lock()

    def configure_retries(self, merchant_id: str, policy: RetryPolicy) -> None:
        with self._lock:
            self._retry_limits[merchant_id] = policy.retry_limit

    def get_retry_policy(self, merchant_id: str) -> EffectiveRetryPolicy:
        with self._lock:
            override = self._retry_limits.get(merchant_id)
        if override is None:
            return EffectiveRetryPolicy(retry_limit=DEFAULT_RETRY_LIMIT, source="default")
        return EffectiveRetryPolicy(retry_limit=override, source="override")

    def reset_retries(self, merchant_id: str) -> None:
        with self._lock:
            self._retry_limits.pop(merchant_id, None)

    def submit(self, request: PaymentRequest) -> PaymentView:
        key = (request.merchant_id, request.idempotency_key)
        with self._lock:
            payment = self._by_key.get(key)
            if payment is None:
                retry_limit = self._retry_limits.get(request.merchant_id, DEFAULT_RETRY_LIMIT)
                payment = Payment(request, retry_limit)
                self._by_key[key] = payment
                self._by_id[payment.id] = payment

        # Keep the repository lock free while calling the provider.
        with payment.lock:
            if request.amount_minor != payment.request.amount_minor:
                raise PaymentConflict
            if payment.status == "pending":
                self._process(payment)
            return payment.view()

    def _process(self, payment: Payment) -> None:
        ambiguous = False
        for number in range(1, payment.retry_limit + 2):
            if number > 1:
                self._sleep(2 ** (number - 2))
            # A lost response can hide a committed charge. Reuse the same provider key.
            outcome = self.provider.charge(payment.id, payment.request.amount_minor)
            payment.attempts.append(Attempt(number=number, outcome=outcome))
            if outcome == Outcome.SUCCESS:
                payment.status = "succeeded"
                return
            if outcome == Outcome.PERMANENT:
                break
            ambiguous |= outcome == Outcome.LOST_RESPONSE
        payment.status = "unknown" if ambiguous else "failed"

    def get(self, payment_id: str) -> PaymentView:
        payment = self._find(payment_id)
        with payment.lock:
            return payment.view()

    def attempts(self, payment_id: str) -> list[Attempt]:
        payment = self._find(payment_id)
        with payment.lock:
            return list(payment.attempts)

    def _find(self, payment_id: str) -> Payment:
        with self._lock:
            return self._by_id[payment_id]
