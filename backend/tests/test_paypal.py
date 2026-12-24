import json

from helpers import register_and_login
from paypal import PayPalError, paypal


def _checkout(client, headers, payload):
    resp = client.post("/payments/checkout", json=payload, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _post_paypal_webhook(client, event, headers=None):
    default_headers = {
        "Content-Type": "application/json",
        "PayPal-Transmission-Id": "tx-1",
        "PayPal-Transmission-Time": "2026-01-01T00:00:00Z",
        "PayPal-Transmission-Sig": "sig",
        "PayPal-Cert-Url": "https://paypal.test/cert",
        "PayPal-Auth-Algo": "SHA256withRSA",
    }
    if headers is not None:
        default_headers.update(headers)
    return client.post("/webhook/paypal", json=event, headers=default_headers)


def _capture_event(reference, order_id, value="5.60", currency="USD"):
    return {
        "event_type": "PAYMENT.CAPTURE.COMPLETED",
        "resource": {
            "id": f"CAP-{order_id}",
            "status": "COMPLETED",
            "custom_id": reference,
            "amount": {"value": value, "currency_code": currency},
            "supplementary_data": {"related_ids": {"order_id": order_id}},
        },
    }


# ---------------------------------------------------------------------------
# Checkout PayPal
# ---------------------------------------------------------------------------
def test_paypal_checkout_creates_order_in_usd(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "subscription", "plan": "pro", "method": "paypal"},
    )

    assert body["provider"] == "paypal"
    assert body["method"] == "paypal"
    assert body["currency"] == "USD"
    assert body["amount_mzn"] == 350
    assert body["amount_charged"] == 5.6
    assert body["status"] == "pending"
    assert body["provider_payment_id"] == "PP-1"
    assert body["checkout_url"].startswith("https://paypal.test/checkoutnow?token=PP-1")

    sent = fake_paypal.created[0]
    assert sent["amount"] == 5.6
    assert sent["currency"] == "USD"
    assert sent["reference"] == body["reference"]
    assert sent["return_url"] == "https://api.clipforge.test/pagamento/sucesso"
    assert sent["cancel_url"] == "https://api.clipforge.test/?pagamento=cancelado"

    # O plano só é ativado depois de a captura ser confirmada
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_paypal_checkout_unavailable_without_credentials(client, monkeypatch):
    monkeypatch.setattr(paypal, "is_configured", lambda: False)
    headers = register_and_login(client)
    resp = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "plan": "pro", "method": "paypal"},
        headers=headers,
    )
    assert resp.status_code == 503


def test_paypal_checkout_provider_error_returns_502(client, fake_paypal):
    fake_paypal.create_error = PayPalError("PayPal fora do ar", status_code=503)
    headers = register_and_login(client)
    resp = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "plan": "pro", "method": "paypal"},
        headers=headers,
    )
    assert resp.status_code == 502
    payments = client.get("/payments/me", headers=headers).json()
    assert len(payments) == 1
    assert payments[0]["status"] == "failed"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_paypal_rejects_credits_purchase(client, fake_paypal):
    headers = register_and_login(client)
    resp = client.post(
        "/payments/checkout",
        json={"purpose": "credits", "package": "pack_10", "method": "paypal"},
        headers=headers,
    )
    assert resp.status_code == 400
    assert "subscri" in resp.json()["detail"].lower()
    assert fake_paypal.created == []
    assert client.get("/payments/me", headers=headers).json() == []
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10

    purchase = client.post(
        "/credits/purchase",
        json={"package": "pack_10", "method": "paypal"},
        headers=headers,
    )
    assert purchase.status_code == 400
    assert fake_paypal.created == []


# ---------------------------------------------------------------------------
# Captura e sincronização
# ---------------------------------------------------------------------------
def test_paypal_sync_captures_approved_order_and_fulfills_plan(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "pro", "method": "paypal"}
    )
    order_id = body["provider_payment_id"]

    # Sem aprovação no PayPal ainda não há captura
    pending = client.post(f"/payments/{body['payment_id']}/sync", headers=headers)
    assert pending.json()["status"] == "pending"
    assert fake_paypal.captured == []

    fake_paypal.mark_order(order_id, "APPROVED")
    synced = client.post(f"/payments/{body['payment_id']}/sync", headers=headers)
    assert synced.status_code == 200, synced.text
    assert synced.json()["status"] == "completed"
    assert fake_paypal.captured == [order_id]
    assert client.get("/auth/me", headers=headers).json()["plan"] == "pro"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 110

    # Sincronizar (ou capturar) de novo não duplica a entrega
    again = client.post(f"/payments/{body['payment_id']}/sync", headers=headers)
    assert again.json()["status"] == "completed"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 110


def test_paypal_get_payment_triggers_capture_when_returning_from_checkout(
    client, fake_paypal
):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "starter", "method": "paypal"}
    )
    assert body["amount_charged"] == 2.4
    fake_paypal.mark_order(body["provider_payment_id"], "APPROVED")

    payment = client.get(f"/payments/{body['payment_id']}", headers=headers)
    assert payment.status_code == 200, payment.text
    assert payment.json()["status"] == "completed"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "starter"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 40


def test_paypal_voided_order_marks_payment_failed(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "starter", "method": "paypal"}
    )
    fake_paypal.mark_order(body["provider_payment_id"], "VOIDED")
    synced = client.post(f"/payments/{body['payment_id']}/sync", headers=headers)
    assert synced.json()["status"] == "failed"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


# ---------------------------------------------------------------------------
# Webhook PayPal
# ---------------------------------------------------------------------------
def test_paypal_webhook_fulfills_payment(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "pro", "method": "paypal"}
    )
    event = _capture_event(body["reference"], body["provider_payment_id"])
    resp = _post_paypal_webhook(client, event)
    assert resp.status_code == 200, resp.text
    assert resp.json()["detail"] == "fulfilled"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "pro"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 110

    replay = _post_paypal_webhook(client, event)
    assert replay.json()["detail"] == "already_fulfilled"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 110


def test_paypal_webhook_matches_by_order_id_without_reference(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "starter", "method": "paypal"}
    )
    event = {
        "event_type": "PAYMENT.CAPTURE.COMPLETED",
        "resource": {
            "id": "CAP-PP-1",
            "status": "COMPLETED",
            "amount": {"value": "2.40", "currency_code": "USD"},
            "supplementary_data": {"related_ids": {"order_id": body["provider_payment_id"]}},
        },
    }
    resp = _post_paypal_webhook(client, event)
    assert resp.json()["detail"] == "fulfilled"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "starter"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 40


def test_paypal_webhook_amount_mismatch_does_not_fulfill(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "pro", "method": "paypal"}
    )
    event = _capture_event(body["reference"], body["provider_payment_id"], value="1.00")
    resp = _post_paypal_webhook(client, event)
    assert resp.json()["detail"] == "amount_mismatch"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_paypal_webhook_currency_mismatch_does_not_fulfill(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "pro", "method": "paypal"}
    )
    event = _capture_event(
        body["reference"], body["provider_payment_id"], value="5.60", currency="MZN"
    )
    resp = _post_paypal_webhook(client, event)
    assert resp.json()["detail"] == "amount_mismatch"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_paypal_webhook_rejects_invalid_signature(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "pro", "method": "paypal"}
    )
    fake_paypal.verify_result = False
    event = _capture_event(body["reference"], body["provider_payment_id"])
    resp = _post_paypal_webhook(client, event)
    assert resp.status_code == 401
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_paypal_webhook_fails_closed_without_webhook_id(client, fake_paypal, monkeypatch):
    monkeypatch.setattr(paypal, "webhook_id", "")
    resp = _post_paypal_webhook(
        client, {"event_type": "PAYMENT.CAPTURE.COMPLETED", "resource": {}}
    )
    assert resp.status_code == 503


def test_paypal_webhook_unknown_reference_is_ignored(client, fake_paypal):
    event = _capture_event("NAOEXISTE", "PP-999")
    resp = _post_paypal_webhook(client, event)
    assert resp.status_code == 200
    assert resp.json()["detail"] == "ignored_unknown_reference"


def test_paypal_webhook_order_id_mismatch_is_ignored(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "pro", "method": "paypal"}
    )
    event = _capture_event(body["reference"], "PP-outro")
    resp = _post_paypal_webhook(client, event)
    assert resp.json()["detail"] == "ignored_payment_id_mismatch"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_paypal_webhook_denied_capture_marks_payment_failed(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "starter", "method": "paypal"}
    )
    event = {
        "event_type": "PAYMENT.CAPTURE.DENIED",
        "resource": {
            "custom_id": body["reference"],
            "supplementary_data": {
                "related_ids": {"order_id": body["provider_payment_id"]}
            },
        },
    }
    resp = _post_paypal_webhook(client, event)
    assert resp.json()["detail"] == "marked_failed"
    payment = client.get(f"/payments/{body['payment_id']}", headers=headers).json()
    assert payment["status"] == "failed"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


# ---------------------------------------------------------------------------
# Retorno do PayPal (/pagamento/sucesso?token=...)
# ---------------------------------------------------------------------------
def test_paypal_return_page_captures_and_fulfills_approved_order(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "pro", "method": "paypal"}
    )
    order_id = body["provider_payment_id"]
    fake_paypal.mark_order(order_id, "APPROVED")

    page = client.get(f"/pagamento/sucesso?token={order_id}&PayerID=PAYER123")
    assert page.status_code == 200
    assert "Pagamento confirmado" in page.text
    assert fake_paypal.captured == [order_id]
    assert client.get("/auth/me", headers=headers).json()["plan"] == "pro"

    revisit = client.get(f"/pagamento/sucesso?token={order_id}")
    assert revisit.status_code == 200
    assert "Pagamento confirmado" in revisit.text
    assert fake_paypal.captured == [order_id]


def test_paypal_return_page_shows_pending_for_unapproved_order(client, fake_paypal):
    headers = register_and_login(client)
    body = _checkout(
        client, headers, {"purpose": "subscription", "plan": "starter", "method": "paypal"}
    )
    page = client.get(f"/pagamento/sucesso?token={body['provider_payment_id']}")
    assert page.status_code == 200
    assert "Pagamento em processamento" in page.text
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10


def test_paypal_return_page_handles_unknown_token(client, fake_paypal):
    resp = client.get("/pagamento/sucesso?token=PP-DESCONHECIDO")
    assert resp.status_code == 200
    assert "Pagamento recebido" in resp.text
