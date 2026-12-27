from app.payment_provider import Outcome
from verification.conftest import assert_one_charge, attempts, submit

SHOP_POLICY = "/merchants/shop/retry-policy"
OTHER_POLICY = "/merchants/other-shop/retry-policy"


def test_effective_policy_distinguishes_default_and_override(scenario):
    with scenario() as (client, _, _):
        inherited = client.get(SHOP_POLICY)
        assert inherited.status_code == 200
        assert inherited.json() == {"retry_limit": 3, "source": "default"}

        for limit in (0, 3):
            updated = client.put(SHOP_POLICY, json={"retry_limit": limit})
            assert updated.status_code == 200
            assert updated.json() == {"retry_limit": limit}
            configured = client.get(SHOP_POLICY)
            assert configured.status_code == 200
            assert configured.json() == {"retry_limit": limit, "source": "override"}


def test_repeatable_reset_restores_default_for_new_payments(scenario):
    with scenario([Outcome.TRANSIENT] * 5) as (client, provider, delays):
        assert client.put(SHOP_POLICY, json={"retry_limit": 0}).status_code == 200
        before = submit(client, key="before-reset")
        assert before["status"] == "failed"
        assert attempts(client, before) == ["transient"]
        assert delays == []

        for _ in range(2):
            response = client.delete(SHOP_POLICY)
            assert response.status_code == 204
            assert response.content == b""
        inherited = client.get(SHOP_POLICY)
        assert inherited.status_code == 200
        assert inherited.json() == {"retry_limit": 3, "source": "default"}

        after = submit(client, key="after-reset")
        assert after["status"] == "failed"
        assert attempts(client, after) == ["transient"] * 4
        assert len(provider.attempts) == 5
        assert delays == [1, 2, 4]


def test_reset_is_scoped_to_one_merchant(scenario):
    with scenario([Outcome.TRANSIENT, Outcome.SUCCESS]) as (client, provider, delays):
        assert client.put(SHOP_POLICY, json={"retry_limit": 1}).status_code == 200
        assert client.put(OTHER_POLICY, json={"retry_limit": 0}).status_code == 200
        assert client.delete(SHOP_POLICY).status_code == 204

        other = client.get(OTHER_POLICY)
        assert other.status_code == 200
        assert other.json() == {"retry_limit": 0, "source": "override"}
        payment = submit(client, merchant="other-shop")
        assert payment["status"] == "failed"
        assert attempts(client, payment) == ["transient"]
        assert len(provider.attempts) == 1
        assert delays == []


def test_reset_preserves_in_flight_policy(scenario):
    delays = []

    def reset_during_backoff(delay):
        delays.append(delay)
        assert client.delete(SHOP_POLICY).status_code == 204

    outcomes = [Outcome.TRANSIENT, Outcome.TRANSIENT, Outcome.SUCCESS]
    with scenario(outcomes, sleeper=reset_during_backoff) as (client, provider, _):
        assert client.put(SHOP_POLICY, json={"retry_limit": 1}).status_code == 200
        payment = submit(client)
        assert payment["status"] == "failed"
        assert attempts(client, payment) == ["transient", "transient"]
        assert len(provider.attempts) == 2
        assert delays == [1]


def test_reset_preserves_ambiguous_payment_replay(scenario, record_property):
    with scenario([Outcome.LOST_RESPONSE]) as (client, provider, delays):
        assert client.put(SHOP_POLICY, json={"retry_limit": 0}).status_code == 200
        payment = submit(client)
        assert payment["status"] == "unknown"
        assert client.delete(SHOP_POLICY).status_code == 204

        assert submit(client) == payment
        assert attempts(client, payment) == ["lost_response"]
        assert len(provider.attempts) == 1
        assert delays == []
        assert_one_charge(provider, record_property)
