import hashlib
import hmac
import json
from typing import Any, Dict, List, Mapping

WEBHOOK_SECRET = "test-webhook-secret"


class FakePaysuite:
    """Substitui as chamadas HTTP à Paysuite, registrando o que foi enviado."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.created: List[Dict[str, Any]] = []
        self.links: List[Dict[str, Any]] = []
        self.next_id = 1
        self.status_response: Dict[str, Any] = {}
        self.create_error: Exception | None = None
        self.link_error: Exception | None = None

    def install(self, monkeypatch) -> "FakePaysuite":
        monkeypatch.setattr(self.client, "is_configured", lambda: True)
        monkeypatch.setattr(self.client, "create_payment", self.create_payment)
        monkeypatch.setattr(self.client, "get_payment", self.get_payment)
        monkeypatch.setattr(self.client, "create_payment_link", self.create_payment_link)
        return self

    def create_payment(self, **kwargs: Any) -> Dict[str, Any]:
        if self.create_error is not None:
            raise self.create_error
        self.created.append(kwargs)
        provider_id = f"ps_{self.next_id}"
        self.next_id += 1
        return {
            "id": provider_id,
            "amount": kwargs["amount_mzn"],
            "reference": kwargs["reference"],
            "status": "pending",
            "checkout_url": f"https://paysuite.test/checkout/{provider_id}",
        }

    def get_payment(self, payment_id: str) -> Dict[str, Any]:
        return dict(self.status_response)

    def create_payment_link(self, **kwargs: Any) -> Dict[str, Any]:
        if self.link_error is not None:
            raise self.link_error
        self.links.append(kwargs)
        return {
            "id": "lnk_1",
            "url": "https://paysuite.test/l/abcdef",
            "qr_code": "data:image/png;base64,AAAA",
            "title": kwargs["title"],
            "amount": kwargs.get("amount_mzn"),
            "currency": "MZN",
            "method": kwargs.get("method"),
            "is_active": True,
        }


class FakePayPal:
    """Substitui as chamadas HTTP ao PayPal (Orders v2), registando o que foi enviado."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.created: List[Dict[str, Any]] = []
        self.captured: List[str] = []
        self.orders: Dict[str, Dict[str, Any]] = {}
        self.next_id = 1
        self.create_error: Exception | None = None
        self.capture_error: Exception | None = None
        self.verify_result = True
        self.verified_events: List[Dict[str, Any]] = []

    def install(self, monkeypatch) -> "FakePayPal":
        monkeypatch.setattr(self.client, "is_configured", lambda: True)
        monkeypatch.setattr(self.client, "create_order", self.create_order)
        monkeypatch.setattr(self.client, "get_order", self.get_order)
        monkeypatch.setattr(self.client, "capture_order", self.capture_order)
        monkeypatch.setattr(
            self.client, "verify_webhook_signature", self.verify_webhook_signature
        )
        return self

    def _payload(self, order_id: str) -> Dict[str, Any]:
        order = self.orders[order_id]
        unit: Dict[str, Any] = {
            "custom_id": order["reference"],
            "invoice_id": order["reference"],
            "amount": {
                "currency_code": order["currency"],
                "value": f"{order['amount']:.2f}",
            },
        }
        if order["status"] == "COMPLETED":
            unit["payments"] = {
                "captures": [
                    {
                        "id": f"CAP-{order_id}",
                        "status": "COMPLETED",
                        "custom_id": order["reference"],
                        "amount": {
                            "currency_code": order["currency"],
                            "value": f"{order['amount']:.2f}",
                        },
                    }
                ]
            }
        return {"id": order_id, "status": order["status"], "purchase_units": [unit]}

    def create_order(self, **kwargs: Any) -> Dict[str, Any]:
        if self.create_error is not None:
            raise self.create_error
        self.created.append(kwargs)
        order_id = f"PP-{self.next_id}"
        self.next_id += 1
        self.orders[order_id] = {
            "reference": kwargs["reference"],
            "amount": kwargs["amount"],
            "currency": kwargs["currency"],
            "status": "CREATED",
        }
        payload = self._payload(order_id)
        payload["approve_url"] = f"https://paypal.test/checkoutnow?token={order_id}"
        return payload

    def get_order(self, order_id: str) -> Dict[str, Any]:
        if order_id not in self.orders:
            return {"id": order_id, "status": "UNKNOWN"}
        return self._payload(order_id)

    def capture_order(self, order_id: str, *, request_id: str | None = None) -> Dict[str, Any]:
        if self.capture_error is not None:
            raise self.capture_error
        if order_id not in self.orders:
            return {"id": order_id, "status": "UNKNOWN"}
        self.captured.append(order_id)
        self.orders[order_id]["status"] = "COMPLETED"
        return self._payload(order_id)

    def verify_webhook_signature(self, headers: Mapping[str, str], event: Dict[str, Any]) -> bool:
        self.verified_events.append({"headers": dict(headers), "event": event})
        return self.verify_result

    def mark_order(self, order_id: str, status: str) -> None:
        self.orders[order_id]["status"] = status


def register_and_login(
    client,
    email: str = "ana@example.com",
    password: str = "senha123",
    phone: str = "+258841234567",
) -> Dict[str, str]:
    resp = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Ana Silva",
            "phone": phone,
        },
    )
    assert resp.status_code == 200, resp.text
    login = client.post("/auth/token", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def sign_payload(payload: bytes, secret: str = WEBHOOK_SECRET) -> str:
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def post_webhook(client, event: Dict[str, Any], secret: str | None = WEBHOOK_SECRET):
    body = json.dumps(event).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if secret is not None:
        headers["X-Signature"] = sign_payload(body, secret)
    return client.post("/webhook/paysuite", content=body, headers=headers)
