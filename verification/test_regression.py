from verification.conftest import AMOUNT, attempts, submit


def test_success_contract(scenario):
    with scenario() as (client, provider, delays):
        payment = submit(client)
        assert payment == {
            "id": payment["id"],
            "merchant_id": "shop",
            "amount_minor": AMOUNT,
            "status": "succeeded",
        }
        assert client.get(f"/payments/{payment['id']}").json() == payment
        assert attempts(client, payment) == ["success"]
        assert len(provider.charges) == 1
        assert delays == []


def test_conflicting_amount(scenario):
    with scenario() as (client, provider, _):
        submit(client)
        response = client.post(
            "/payments",
            json={"merchant_id": "shop", "idempotency_key": "order", "amount_minor": AMOUNT + 1},
        )
        assert response.status_code == 409
        assert len(provider.charges) == 1


def test_payment_keys_are_merchant_scoped(scenario):
    with scenario() as (client, provider, _):
        assert submit(client)["id"] != submit(client, merchant="another-shop")["id"]
        assert len(provider.charges) == 2
