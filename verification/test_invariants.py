from concurrent.futures import ThreadPoolExecutor
from threading import Event

from fastapi.testclient import TestClient

from app.main import create_app
from app.payment_provider import Outcome, SimulatedProvider
from verification.conftest import AMOUNT, assert_one_charge, attempts, submit


def test_completed_payment_replay(scenario, record_property):
    with scenario() as (client, provider, _):
        payment = submit(client)
        assert submit(client) == payment
        assert len(provider.attempts) == 1
        assert_one_charge(provider, record_property)


def test_permanent_failure_is_terminal(scenario):
    with scenario([Outcome.PERMANENT, Outcome.SUCCESS]) as (client, provider, delays):
        payment = submit(client)
        assert payment["status"] == "failed"
        assert submit(client) == payment
        assert attempts(client, payment) == ["permanent"]
        assert len(provider.attempts) == 1
        assert not provider.charges and not delays


def test_concurrent_submissions(record_property):
    entered = Event()
    release = Event()
    second_dispatched = Event()

    class PausedProvider(SimulatedProvider):
        def charge(self, key, amount_minor):
            entered.set()
            assert release.wait(timeout=5), "the verification harness did not release the provider"
            return super().charge(key, amount_minor)

    provider = PausedProvider()
    app = create_app(provider)

    @app.middleware("http")
    async def observe_request(request, call_next):
        if request.headers.get("x-verification-request") == "second":
            second_dispatched.set()
        return await call_next(request)

    with TestClient(app) as client, ThreadPoolExecutor(2) as executor:
        first = executor.submit(submit, client)
        try:
            assert entered.wait(timeout=5)
            second = executor.submit(
                client.post,
                "/payments",
                json={"merchant_id": "shop", "idempotency_key": "order", "amount_minor": AMOUNT},
                headers={"x-verification-request": "second"},
            )
            assert second_dispatched.wait(timeout=5)
        finally:
            release.set()
        response = second.result(timeout=5)
        assert response.status_code == 201
        assert first.result(timeout=5) == response.json()
        assert len(provider.attempts) == 1
        assert_one_charge(provider, record_property)
