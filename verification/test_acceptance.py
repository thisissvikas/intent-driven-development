from app.payment_provider import Outcome
from verification.conftest import assert_one_charge, attempts, submit


def test_exhaustion(scenario):
    with scenario([Outcome.TRANSIENT] * 5) as (client, provider, _):
        payment = submit(client)
        assert payment["status"] == "failed"
        assert attempts(client, payment) == ["transient"] * 4
        assert len(provider.attempts) == 4
        assert not provider.charges


def test_backoff(scenario):
    with scenario([Outcome.TRANSIENT] * 3) as (client, provider, delays):
        assert submit(client)["status"] == "succeeded"
        assert delays == [1, 2, 4]
        assert len(provider.attempts) == 4


def test_transient_recovery(scenario):
    with scenario([Outcome.TRANSIENT, Outcome.SUCCESS, Outcome.PERMANENT]) as (
        client,
        provider,
        delays,
    ):
        payment = submit(client)
        assert payment["status"] == "succeeded"
        assert attempts(client, payment) == ["transient", "success"]
        assert len(provider.attempts) == 2
        assert delays == [1]


def test_charge_survives_lost_response(scenario, record_property):
    with scenario([Outcome.LOST_RESPONSE, Outcome.SUCCESS]) as (client, provider, delays):
        payment = submit(client)
        assert payment["status"] == "succeeded"
        assert attempts(client, payment) == ["lost_response", "success"]
        assert delays == [1]
        assert_one_charge(provider, record_property)
