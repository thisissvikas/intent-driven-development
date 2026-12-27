from app.payment_provider import Outcome
from verification.conftest import assert_one_charge, attempts, submit


def configure(client, limit, merchant="shop"):
    return client.put(f"/merchants/{merchant}/retry-policy", json={"retry_limit": limit})


def test_zero_retries(scenario, record_property):
    with scenario([Outcome.LOST_RESPONSE]) as (client, provider, delays):
        assert configure(client, 0).json() == {"retry_limit": 0}
        payment = submit(client)
        assert payment["status"] == "unknown"
        assert attempts(client, payment) == ["lost_response"]
        assert submit(client) == payment
        assert len(provider.attempts) == 1
        assert delays == []
        assert_one_charge(provider, record_property)


def test_lower_limit(scenario):
    with scenario([Outcome.TRANSIENT] * 3) as (client, provider, delays):
        assert configure(client, 1).status_code == 200
        payment = submit(client)
        assert payment["status"] == "failed"
        assert attempts(client, payment) == ["transient"] * 2
        assert len(provider.attempts) == 2
        assert delays == [1]


def test_in_flight_policy_is_stable(scenario):
    delays = []

    def update_during_backoff(delay):
        delays.append(delay)
        assert configure(client, 0).status_code == 200

    with scenario([Outcome.TRANSIENT] * 2, sleeper=update_during_backoff) as (client, _, _):
        assert configure(client, 2).status_code == 200
        assert submit(client)["status"] == "succeeded"
        assert delays == [1, 2]


def test_default_limit(scenario):
    with scenario([Outcome.TRANSIENT] * 4) as (client, provider, delays):
        assert submit(client)["status"] == "failed"
        assert len(provider.attempts) == 4
        assert delays == [1, 2, 4]


def test_invalid_limits(scenario):
    with scenario([Outcome.TRANSIENT] * 2) as (client, provider, _):
        assert configure(client, 1).status_code == 200
        for value in (-1, 4, 1.0, "2", True, None):
            assert configure(client, value).status_code == 422, value
        assert client.put("/merchants/shop/retry-policy", json={}).status_code == 422
        assert submit(client)["status"] == "failed"
        assert len(provider.attempts) == 2


def test_configured_lost_response(scenario, record_property):
    with scenario([Outcome.LOST_RESPONSE]) as (client, provider, delays):
        assert configure(client, 1).status_code == 200
        payment = submit(client)
        assert payment["status"] == "succeeded"
        assert attempts(client, payment) == ["lost_response", "success"]
        assert delays == [1]
        assert_one_charge(provider, record_property)


def test_merchant_isolation(scenario):
    with scenario([Outcome.TRANSIENT] * 2) as (client, provider, delays):
        assert configure(client, 0, merchant="shop").status_code == 200
        assert submit(client)["status"] == "failed"
        assert submit(client, merchant="other")["status"] == "succeeded"
        assert len(provider.attempts) == 3
        assert delays == [1]
