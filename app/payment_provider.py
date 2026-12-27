from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from threading import Lock


class Outcome(StrEnum):
    SUCCESS = "success"
    PERMANENT = "permanent"
    TRANSIENT = "transient"
    LOST_RESPONSE = "lost_response"


@dataclass(frozen=True)
class Charge:
    key: str
    amount_minor: int


@dataclass(frozen=True)
class ProviderAttempt:
    key: str
    outcome: Outcome
    replay: bool


class SimulatedProvider:
    """Record provider calls and committed charges independently of the service."""

    def __init__(self, outcomes: Iterable[Outcome] = ()) -> None:
        self._outcomes = deque(outcomes)
        self._charges: dict[str, Charge] = {}
        self._attempts: list[ProviderAttempt] = []
        self._lock = Lock()

    def charge(self, key: str, amount_minor: int) -> Outcome:
        with self._lock:
            existing = self._charges.get(key)
            if existing:
                if existing.amount_minor != amount_minor:
                    raise ValueError("provider key reused for a different amount")
                self._attempts.append(ProviderAttempt(key, Outcome.SUCCESS, replay=True))
                return Outcome.SUCCESS

            outcome = self._outcomes.popleft() if self._outcomes else Outcome.SUCCESS
            self._attempts.append(ProviderAttempt(key, outcome, replay=False))
            if outcome in (Outcome.SUCCESS, Outcome.LOST_RESPONSE):
                self._charges[key] = Charge(key, amount_minor)
            return outcome

    @property
    def charges(self) -> tuple[Charge, ...]:
        with self._lock:
            return tuple(self._charges.values())

    @property
    def attempts(self) -> tuple[ProviderAttempt, ...]:
        with self._lock:
            return tuple(self._attempts)
