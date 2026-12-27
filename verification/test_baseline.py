import pytest

from app.payment_provider import Outcome
from verification.conftest import assert_one_charge, attempts, submit

pytestmark = pytest.mark.baseline


def test_baseline_transient_has_no_retry(scenario):
    with scenario([Outcome.TRANSIENT, Outcome.SUCCESS]) as (client, provider, delays):
        payment = submit(client)
        assert payment["status"] == "failed"
        assert attempts(client, payment) == ["transient"]
        assert not provider.charges and not delays


def test_baseline_lost_response_stays_unknown(scenario, record_property):
    with scenario([Outcome.LOST_RESPONSE]) as (client, provider, delays):
        payment = submit(client)
        assert payment["status"] == "unknown"
        assert submit(client) == payment
        assert attempts(client, payment) == ["lost_response"]
        assert delays == []
        assert_one_charge(provider, record_property)
