from config import settings
from helpers import register_and_login
from payments import paysuite

HOSTED_PRO_LINK = "https://paysuite.tech/l/k0h9kj54dfx4"


def _checkout(client, headers, payload):
    resp = client.post("/payments/checkout", json=payload, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_checkout_with_link_method_returns_hosted_link(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "subscription", "plan": "pro", "method": "link"},
    )
    assert body["method"] == "link"
    assert body["provider"] == "paysuite"
    assert body["currency"] == "MZN"
    assert body["amount_mzn"] == 350
    assert body["status"] == "pending"
    assert body["checkout_url"] == HOSTED_PRO_LINK
    # Não é criado nenhum pagamento na API Paysuite: o link é alojado.
    assert fake_paysuite.created == []
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_checkout_falls_back_to_hosted_link_without_api_token(
    client, fake_paysuite, monkeypatch
):
    monkeypatch.setattr(paysuite, "is_configured", lambda: False)
    headers = register_and_login(client)

    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "pro", "method": "mpesa"}
    )
    assert body["method"] == "link"
    assert body["checkout_url"] == HOSTED_PRO_LINK

    # Itens sem link configurado continuam indisponíveis
    starter = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "plan": "starter", "method": "mpesa"},
        headers=headers,
    )
    assert starter.status_code == 503


def test_checkout_link_without_configured_link_returns_400(client, fake_paysuite):
    headers = register_and_login(client)
    resp = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "plan": "starter", "method": "link"},
        headers=headers,
    )
    assert resp.status_code == 400
    assert client.get("/payments/me", headers=headers).json() == []


def test_checkout_link_uses_configured_package_link(
    client, fake_paysuite, monkeypatch
):
    monkeypatch.setattr(
        settings,
        "PAYSUITE_PAYMENT_LINKS",
        '{"pack_10": "https://paysuite.tech/l/pack10"}',
    )
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "credits", "package": "pack_10", "method": "link"},
    )
    assert body["checkout_url"] == "https://paysuite.tech/l/pack10"
    assert body["amount_mzn"] == 100
    assert body["credit_package"] == "pack_10"


def test_link_payment_is_not_synced_automatically(client, fake_paysuite, monkeypatch):
    monkeypatch.setattr(paysuite, "is_configured", lambda: False)
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "pro", "method": "link"}
    )
    synced = client.post(f"/payments/{body['payment_id']}/sync", headers=headers)
    assert synced.status_code == 200
    assert synced.json()["status"] == "pending"


def test_internal_confirm_fulfills_link_payment(client, fake_paysuite, monkeypatch):
    monkeypatch.setattr(paysuite, "is_configured", lambda: False)
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "pro", "method": "link"}
    )
    url = f"/internal/payments/{body['payment_id']}/confirm"

    assert client.post(url).status_code == 401
    assert client.post(url, headers={"X-Internal-API-Key": "errada"}).status_code == 401

    confirmed = client.post(url, headers={"X-Internal-API-Key": "test-internal-key"})
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "completed"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "pro"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 110

    # Idempotente: confirmar de novo não volta a dar créditos
    again = client.post(url, headers={"X-Internal-API-Key": "test-internal-key"})
    assert again.status_code == 200
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 110


def test_internal_confirm_unknown_payment_returns_404(client):
    resp = client.post(
        "/internal/payments/999/confirm", headers={"X-Internal-API-Key": "test-internal-key"}
    )
    assert resp.status_code == 404
