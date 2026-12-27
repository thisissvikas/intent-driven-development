import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.payment_provider import Outcome, SimulatedProvider

PAYMENT = {"merchant_id": "shop", "idempotency_key": "order", "amount_minor": 100_000}


def test_create_and_get():
    with TestClient(create_app()) as client:
        response = client.post("/payments", json=PAYMENT)
        assert response.status_code == 201
        payment = response.json()
        assert payment["status"] == "succeeded"
        assert client.get(f"/payments/{payment['id']}").json() == payment
        assert client.get(f"/payments/{payment['id']}/attempts").json() == [
            {"number": 1, "outcome": "success"}
        ]


def test_provider_permanent_failure():
    provider = SimulatedProvider([Outcome.PERMANENT])
    with TestClient(create_app(provider)) as client:
        assert client.post("/payments", json=PAYMENT).json()["status"] == "failed"
        assert len(provider.attempts) == 1


@pytest.mark.parametrize("url", ["/payments/missing", "/payments/missing/attempts"])
def test_unknown_payment(url):
    with TestClient(create_app()) as client:
        assert client.get(url).status_code == 404


def test_amount_validation():
    with TestClient(create_app()) as client:
        assert client.post("/payments", json={**PAYMENT, "amount_minor": 0}).status_code == 422


def test_retries_ordinary_transient_failure():
    provider = SimulatedProvider([Outcome.TRANSIENT, Outcome.SUCCESS])
    sleeps = []
    with TestClient(create_app(provider, sleeps.append)) as client:
        assert client.post("/payments", json=PAYMENT).json()["status"] == "succeeded"
        assert sleeps == [1]


@pytest.mark.parametrize(
    ("method", "body"), [("GET", None), ("PUT", {"retry_limit": 0}), ("DELETE", None)]
)
def test_retry_policy_routes_share_merchant_id_validation(method, body):
    merchant_id = "m" * 81
    with TestClient(create_app()) as client:
        response = client.request(method, f"/merchants/{merchant_id}/retry-policy", json=body)
        assert response.status_code == 422
        assert any(error["loc"] == ["path", "merchant_id"] for error in response.json()["detail"])
