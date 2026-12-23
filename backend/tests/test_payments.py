from config import settings
from helpers import post_webhook, register_and_login
from payments import PaysuiteError, paysuite


def _checkout(client, headers, payload):
    resp = client.post("/payments/checkout", json=payload, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


# ---------------------------------------------------------------------------
# Checkout
# ---------------------------------------------------------------------------
def test_checkout_requires_auth(client):
    resp = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "plan": "starter", "method": "mpesa"},
    )
    assert resp.status_code == 401


def test_checkout_subscription_derives_amount_and_calls_paysuite(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "subscription", "plan": "starter", "method": "mpesa"},
    )

    assert body["purpose"] == "subscription"
    assert body["plan"] == "starter"
    assert body["amount_mzn"] == 150
    assert body["status"] == "pending"
    assert body["method"] == "mpesa"
    assert body["checkout_url"] == f"https://paysuite.test/checkout/{body['paysuite_payment_id']}"

    sent = fake_paysuite.created[0]
    assert sent["amount_mzn"] == 150
    assert sent["method"] == "mpesa"
    assert sent["reference"] == body["reference"]
    assert sent["reference"].isalnum() and len(sent["reference"]) <= 50
    assert sent["webhook_url"] == "https://api.clipforge.test/webhook/paysuite"
    assert sent["return_url"] == "https://api.clipforge.test/pagamento/sucesso"

    # Plano só é ativado após a confirmação do pagamento
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_checkout_ignores_client_supplied_amount(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {
            "purpose": "subscription",
            "plan": "pro",
            "method": "emola",
            "amount_mzn": 1,
            "amount": 1,
        },
    )
    assert body["amount_mzn"] == 350
    assert fake_paysuite.created[0]["amount_mzn"] == 350


def test_checkout_rejects_free_plan_and_missing_fields(client, fake_paysuite):
    headers = register_and_login(client)

    free = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "plan": "free", "method": "mpesa"},
        headers=headers,
    )
    assert free.status_code == 400

    missing_plan = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "method": "mpesa"},
        headers=headers,
    )
    assert missing_plan.status_code == 400

    missing_package = client.post(
        "/payments/checkout",
        json={"purpose": "credits", "method": "mpesa"},
        headers=headers,
    )
    assert missing_package.status_code == 400

    bad_method = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "plan": "starter", "method": "visa"},
        headers=headers,
    )
    assert bad_method.status_code == 422
    assert fake_paysuite.created == []


def test_subscribe_route_creates_checkout(client, fake_paysuite):
    headers = register_and_login(client)
    resp = client.post(
        "/users/me/subscribe",
        json={"plan": "starter", "method": "mpesa"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["amount_mzn"] == 150
    assert resp.json()["checkout_url"].startswith("https://paysuite.test/checkout/")


def test_checkout_unavailable_when_paysuite_not_configured(client, monkeypatch):
    monkeypatch.setattr(paysuite, "is_configured", lambda: False)
    headers = register_and_login(client)

    resp = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "plan": "starter", "method": "mpesa"},
        headers=headers,
    )
    assert resp.status_code == 503

    link = client.post(
        "/payments/links",
        json={"purpose": "subscription", "plan": "starter", "method": "mpesa"},
        headers=headers,
    )
    assert link.status_code == 503
    assert client.get("/payments/options").json()["paysuite_configured"] is False


def test_checkout_provider_error_returns_502_and_marks_failed(client, fake_paysuite):
    fake_paysuite.create_error = PaysuiteError("Paysuite fora do ar", status_code=503)
    headers = register_and_login(client)

    resp = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "plan": "starter", "method": "mpesa"},
        headers=headers,
    )
    assert resp.status_code == 502

    payments = client.get("/payments/me", headers=headers).json()
    assert len(payments) == 1
    assert payments[0]["status"] == "failed"


# ---------------------------------------------------------------------------
# Webhook
# ---------------------------------------------------------------------------
def test_webhook_rejects_invalid_signature(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "subscription", "plan": "starter", "method": "mpesa"},
    )
    event = {
        "event": "payment.success",
        "data": {"id": body["paysuite_payment_id"], "amount": 150, "reference": body["reference"]},
    }
    resp = post_webhook(client, event, secret="segredo-errado")
    assert resp.status_code == 401
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_webhook_without_signature_rejected(client, fake_paysuite):
    resp = post_webhook(client, {"event": "payment.success", "data": {}}, secret=None)
    assert resp.status_code == 401


def test_webhook_fails_closed_without_secret(client, fake_paysuite, monkeypatch):
    monkeypatch.setattr(paysuite, "webhook_secret", "")
    resp = post_webhook(client, {"event": "payment.success", "data": {}})
    assert resp.status_code == 503


def test_webhook_rejects_invalid_json(client):
    resp = client.post(
        "/webhook/paysuite",
        content=b"nao-e-json",
        headers={"X-Signature": "qualquer"},
    )
    # Sem assinatura válida -> 401 antes do parse
    assert resp.status_code == 401


def test_webhook_success_activates_subscription_and_grants_monthly_credits(
    client, fake_paysuite
):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "subscription", "plan": "starter", "method": "mpesa"},
    )
    event = {
        "event": "payment.success",
        "data": {
            "id": body["paysuite_payment_id"],
            "amount": "150.00",
            "reference": body["reference"],
            "status": "completed",
        },
    }
    resp = post_webhook(client, event)
    assert resp.status_code == 200
    assert resp.json()["detail"] == "fulfilled"

    me = client.get("/auth/me", headers=headers).json()
    assert me["plan"] == "starter"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 40
    assert client.get("/users/me/stats", headers=headers).json()["videos_limit"] == 30

    payment = client.get(f"/payments/{body['payment_id']}", headers=headers).json()
    assert payment["status"] == "completed"
    assert payment["completed_at"] is not None

    # Replay do mesmo webhook é idempotente
    replay = post_webhook(client, event)
    assert replay.status_code == 200
    assert replay.json()["detail"] == "already_fulfilled"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 40

    transactions = client.get("/credits/transactions", headers=headers).json()
    bonus = [t for t in transactions if t["type"] == "bonus" and t["amount"] == 30]
    assert len(bonus) == 1


def test_webhook_amount_mismatch_does_not_fulfill(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "subscription", "plan": "starter", "method": "mpesa"},
    )
    event = {
        "event": "payment.success",
        "data": {"id": body["paysuite_payment_id"], "amount": 1, "reference": body["reference"]},
    }
    resp = post_webhook(client, event)
    assert resp.status_code == 200
    assert resp.json()["detail"] == "amount_mismatch"

    payment = client.get(f"/payments/{body['payment_id']}", headers=headers).json()
    assert payment["status"] == "pending"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10


def test_webhook_non_numeric_amount_does_not_fulfill(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "subscription", "plan": "starter", "method": "mpesa"},
    )
    event = {
        "event": "payment.success",
        "data": {
            "id": body["paysuite_payment_id"],
            "amount": "nao-e-numero",
            "reference": body["reference"],
        },
    }
    resp = post_webhook(client, event)
    assert resp.status_code == 200
    assert resp.json()["detail"] == "amount_mismatch"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_webhook_payment_id_mismatch_is_ignored(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "subscription", "plan": "starter", "method": "mpesa"},
    )
    event = {
        "event": "payment.success",
        "data": {"id": "ps_outro", "amount": 150, "reference": body["reference"]},
    }
    resp = post_webhook(client, event)
    assert resp.status_code == 200
    assert resp.json()["detail"] == "ignored_payment_id_mismatch"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_webhook_unknown_reference_is_ignored(client, fake_paysuite):
    event = {
        "event": "payment.success",
        "data": {"id": "ps_x", "amount": 100, "reference": "NAOEXISTE123"},
    }
    resp = post_webhook(client, event)
    assert resp.status_code == 200
    assert resp.json()["detail"] == "ignored_unknown_reference"


def test_webhook_failed_event_marks_payment_failed(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "subscription", "plan": "starter", "method": "mpesa"},
    )
    event = {
        "event": "payment.failed",
        "data": {"id": body["paysuite_payment_id"], "amount": 150, "reference": body["reference"]},
    }
    resp = post_webhook(client, event)
    assert resp.status_code == 200
    assert resp.json()["detail"] == "marked_failed"

    payment = client.get(f"/payments/{body['payment_id']}", headers=headers).json()
    assert payment["status"] == "failed"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "free"


def test_webhook_alias_route_works(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "credits", "package": "pack_10", "method": "mpesa"},
    )
    import json

    from helpers import sign_payload

    event = {
        "event": "payment.success",
        "data": {"id": body["paysuite_payment_id"], "amount": 100, "reference": body["reference"]},
    }
    raw = json.dumps(event).encode()
    resp = client.post(
        "/payments/webhook/paysuite",
        content=raw,
        headers={"X-Signature": sign_payload(raw), "Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    assert resp.json()["detail"] == "fulfilled"


# ---------------------------------------------------------------------------
# Créditos e sincronização
# ---------------------------------------------------------------------------
def test_credits_purchase_only_credits_after_webhook(client, fake_paysuite):
    headers = register_and_login(client)
    resp = client.post(
        "/credits/purchase",
        json={"package": "pack_10", "method": "emola"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["purpose"] == "credits"
    assert body["credit_package"] == "pack_10"
    assert body["amount_mzn"] == 100
    assert fake_paysuite.created[0]["method"] == "emola"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10

    event = {
        "event": "payment.success",
        "data": {"id": body["paysuite_payment_id"], "amount": 100, "reference": body["reference"]},
    }
    assert post_webhook(client, event).json()["detail"] == "fulfilled"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 20

    replay = post_webhook(client, event)
    assert replay.json()["detail"] == "already_fulfilled"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 20


def test_payment_sync_fulfills_pending_payment(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "subscription", "plan": "pro", "method": "mpesa"},
    )
    fake_paysuite.status_response = {
        "id": body["paysuite_payment_id"],
        "amount": 350,
        "reference": body["reference"],
        "status": "completed",
    }
    synced = client.post(
        f"/payments/{body['payment_id']}/sync", headers=headers
    )
    assert synced.status_code == 200, synced.text
    assert synced.json()["status"] == "completed"
    assert client.get("/auth/me", headers=headers).json()["plan"] == "pro"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 110

    # Sincronizar de novo não duplica créditos
    again = client.post(f"/payments/{body['payment_id']}/sync", headers=headers)
    assert again.status_code == 200
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 110


def test_payment_sync_failure_marks_failed(client, fake_paysuite):
    headers = register_and_login(client)
    body = _checkout(
        client,
        headers,
        {"purpose": "credits", "package": "pack_50", "method": "mpesa"},
    )
    fake_paysuite.status_response = {
        "id": body["paysuite_payment_id"],
        "amount": 450,
        "reference": body["reference"],
        "status": "failed",
    }
    synced = client.post(f"/payments/{body['payment_id']}/sync", headers=headers)
    assert synced.json()["status"] == "failed"
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10


def test_payments_are_scoped_to_owner(client, fake_paysuite):
    headers_a = register_and_login(client, email="ana@example.com")
    headers_b = register_and_login(client, email="bruno@example.com")
    body = _checkout(
        client,
        headers_a,
        {"purpose": "credits", "package": "pack_10", "method": "mpesa"},
    )

    assert client.get(f"/payments/{body['payment_id']}", headers=headers_b).status_code == 404
    assert (
        client.post(f"/payments/{body['payment_id']}/sync", headers=headers_b).status_code
        == 404
    )
    assert client.get("/payments/me", headers=headers_b).json() == []
    assert len(client.get("/payments/me", headers=headers_a).json()) == 1


# ---------------------------------------------------------------------------
# Links de pagamento e opções
# ---------------------------------------------------------------------------
def test_create_payment_link_derives_amount(client, fake_paysuite):
    headers = register_and_login(client)
    resp = client.post(
        "/payments/links",
        json={"purpose": "subscription", "plan": "pro", "method": "emola"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["url"] == "https://paysuite.test/l/abcdef"
    assert data["amount_mzn"] == 350
    assert data["method"] == "emola"
    assert data["title"].startswith("Assinatura Pro")

    sent = fake_paysuite.links[0]
    assert sent["amount_mzn"] == 350
    assert sent["amount_mode"] == "fixed"
    assert sent["method"] == "emola"

    invalid = client.post(
        "/payments/links",
        json={"purpose": "subscription", "plan": "free", "method": "emola"},
        headers=headers,
    )
    assert invalid.status_code == 400


def test_payment_options_lists_catalog_and_dashboard_links(client, monkeypatch):
    monkeypatch.setattr(
        settings,
        "PAYSUITE_PAYMENT_LINKS",
        '{"mpesa": "https://paysuite.tech/l/abc", "emola": "https://paysuite.tech/l/def"}',
    )
    options = client.get("/payments/options").json()
    assert options["methods"] == ["mpesa", "emola", "paypal", "link"]
    assert options["paysuite_configured"] is True
    assert options["paypal_configured"] is True
    assert [p["id"] for p in options["plans"]] == ["free", "starter", "pro", "business"]
    assert len(options["credit_packages"]) == 3
    assert options["payment_links"]["mpesa"] == "https://paysuite.tech/l/abc"
    # O link alojado da assinatura Pro está disponível por omissão.
    assert options["payment_links"]["pro"] == "https://paysuite.tech/l/k0h9kj54dfx4"
    pro = [p for p in options["plans"] if p["id"] == "pro"][0]
    assert pro["price_usd"] == 5.6
