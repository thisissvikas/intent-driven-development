from collections.abc import Callable, Iterable
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.payment_provider import Outcome, SimulatedProvider

AMOUNT = 100_000  # ₹1,000 in paise.


@pytest.fixture
def scenario():
    @contextmanager
    def open_scenario(
        outcomes: Iterable[Outcome] = (),
        provider: SimulatedProvider | None = None,
        sleeper: Callable[[float], None] | None = None,
    ):
        delays: list[float] = []
        provider = provider if provider is not None else SimulatedProvider(outcomes)
        with TestClient(create_app(provider, sleeper or delays.append)) as client:
            yield client, provider, delays

    return open_scenario


def submit(client, merchant="shop", key="order", amount=AMOUNT):
    response = client.post(
        "/payments",
        json={"merchant_id": merchant, "idempotency_key": key, "amount_minor": amount},
    )
    assert response.status_code == 201
    return response.json()


def attempts(client, payment):
    response = client.get(f"/payments/{payment['id']}/attempts")
    assert response.status_code == 200
    return [attempt["outcome"] for attempt in response.json()]


def assert_one_charge(provider, record_property):
    charges = provider.charges
    observed = {
        "expected_charges": 1,
        "observed_charges": len(charges),
        "expected_total_minor": AMOUNT,
        "observed_total_minor": sum(charge.amount_minor for charge in charges),
    }
    for key, value in observed.items():
        record_property(key, value)
    assert len(charges) == 1 and observed["observed_total_minor"] == AMOUNT, observed
