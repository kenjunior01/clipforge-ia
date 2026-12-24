# ClipForge IA — Cliente da API PayPal (Orders v2)
# Documentação: https://developer.paypal.com/docs/api/orders/v2/
import base64
import logging
import threading
import time
from typing import Any, Dict, Mapping, Optional
from urllib.parse import quote

import requests

from config import settings

logger = logging.getLogger("clipforge.paypal")

LIVE_BASE_URL = "https://api-m.paypal.com"
SANDBOX_BASE_URL = "https://api-m.sandbox.paypal.com"


class PayPalError(Exception):
    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        payload: Optional[Dict[str, Any]] = None,
        issue: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}
        self.issue = issue


class PayPalClient:
    """Cliente HTTP da API REST PayPal (OAuth2 + Orders v2 + webhooks)."""

    def __init__(self) -> None:
        self.client_id = settings.PAYPAL_CLIENT_ID or ""
        self.client_secret = settings.PAYPAL_CLIENT_SECRET or ""
        self.api_override = (settings.PAYPAL_API_BASE_URL or "").strip().rstrip("/")
        self.mode = (settings.PAYPAL_MODE or "auto").strip().lower()
        self.webhook_id = settings.PAYPAL_WEBHOOK_ID or ""
        self.timeout = settings.PAYPAL_TIMEOUT_SECONDS
        self._token: Optional[str] = None
        self._token_expires_at = 0.0
        self._token_lock = threading.Lock()
        self._resolved_base: Optional[str] = None

    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    def _candidate_bases(self) -> list[str]:
        if self.api_override:
            return [self.api_override]
        if self.mode == "live":
            return [LIVE_BASE_URL]
        if self.mode == "sandbox":
            return [SANDBOX_BASE_URL]
        bases = [LIVE_BASE_URL, SANDBOX_BASE_URL]
        if self._resolved_base:
            return [self._resolved_base] + [b for b in bases if b != self._resolved_base]
        return bases

    @property
    def base_url(self) -> str:
        if self._resolved_base:
            return self._resolved_base
        return self._candidate_bases()[0]

    # ------------------------------------------------------------------
    # OAuth2 (client credentials)
    # ------------------------------------------------------------------
    def _basic_auth(self) -> str:
        raw = f"{self.client_id}:{self.client_secret}".encode("utf-8")
        return "Basic " + base64.b64encode(raw).decode("ascii")

    def _access_token(self, force_refresh: bool = False) -> str:
        if not self.is_configured():
            raise PayPalError(
                "PayPal não configurado: defina PAYPAL_CLIENT_ID e PAYPAL_CLIENT_SECRET"
            )
        with self._token_lock:
            now = time.monotonic()
            if not force_refresh and self._token and now < self._token_expires_at:
                return self._token
            candidates = self._candidate_bases()
            last_error: Optional[PayPalError] = None
            for index, base_url in enumerate(candidates):
                try:
                    response = requests.post(
                        f"{base_url}/v1/oauth2/token",
                        data={"grant_type": "client_credentials"},
                        headers={
                            "Authorization": self._basic_auth(),
                            "Content-Type": "application/x-www-form-urlencoded",
                            "Accept": "application/json",
                        },
                        timeout=self.timeout,
                    )
                except requests.RequestException as exc:
                    raise PayPalError(f"Falha de comunicação com PayPal: {exc}") from exc
                try:
                    payload = response.json()
                except ValueError:
                    payload = {}
                if (
                    response.status_code < 400
                    and isinstance(payload, dict)
                    and payload.get("access_token")
                ):
                    self._resolved_base = base_url
                    self._token = str(payload["access_token"])
                    try:
                        lifetime = max(60, int(payload.get("expires_in") or 3200) - 60)
                    except (TypeError, ValueError):
                        lifetime = 3120
                    self._token_expires_at = now + lifetime
                    return self._token
                error_code = (
                    payload.get("error") if isinstance(payload, dict) else None
                )
                message = None
                if isinstance(payload, dict):
                    message = payload.get("error_description") or error_code
                if error_code == "invalid_client":
                    message = (
                        "Credenciais PayPal rejeitadas (invalid_client). "
                        "Verifique PAYPAL_CLIENT_ID e PAYPAL_CLIENT_SECRET."
                    )
                last_error = PayPalError(
                    message or f"PayPal respondeu {response.status_code}",
                    status_code=response.status_code,
                    payload=payload if isinstance(payload, dict) else {},
                )
                # Em modo automático, credenciais live falham em sandbox e vice-versa.
                if index + 1 < len(candidates) and error_code in (
                    "invalid_client",
                    "invalid_grant",
                ):
                    continue
                raise last_error
            raise last_error or PayPalError("PayPal não configurado")

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[Dict[str, Any]] = None,
        request_id: Optional[str] = None,
        _retry: bool = True,
    ) -> Dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self._access_token()}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if request_id:
            headers["PayPal-Request-Id"] = request_id[:108]
        try:
            response = requests.request(
                method,
                f"{self.base_url}{path}",
                headers=headers,
                json=json_body,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise PayPalError(f"Falha de comunicação com PayPal: {exc}") from exc

        if response.status_code == 401 and _retry:
            self._access_token(force_refresh=True)
            return self._request(
                method,
                path,
                json_body=json_body,
                request_id=request_id,
                _retry=False,
            )

        try:
            payload = response.json()
        except ValueError:
            payload = {}
        if response.status_code >= 400:
            payload_dict = payload if isinstance(payload, dict) else {}
            details = payload_dict.get("details")
            issue = None
            if isinstance(details, list) and details and isinstance(details[0], dict):
                issue = details[0].get("issue")
            message = payload_dict.get("message") or payload_dict.get("error_description")
            raise PayPalError(
                message or f"PayPal respondeu {response.status_code}",
                status_code=response.status_code,
                payload=payload_dict,
                issue=issue,
            )
        return payload if isinstance(payload, dict) else {}

    # ------------------------------------------------------------------
    # Orders v2
    # ------------------------------------------------------------------
    @staticmethod
    def _approval_link(order: Dict[str, Any]) -> Optional[str]:
        links = order.get("links")
        if not isinstance(links, list):
            return None
        for link in links:
            if not isinstance(link, dict):
                continue
            if link.get("rel") in ("payer-action", "approve") and link.get("href"):
                return str(link["href"])
        return None

    def create_order(
        self,
        *,
        amount: float,
        currency: str,
        reference: str,
        description: Optional[str] = None,
        return_url: Optional[str] = None,
        cancel_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        experience: Dict[str, Any] = {
            "brand_name": "ClipForge IA",
            "locale": "pt-PT",
            "user_action": "PAY_NOW",
            "shipping_preference": "NO_SHIPPING",
        }
        if return_url:
            experience["return_url"] = return_url
        if cancel_url:
            experience["cancel_url"] = cancel_url
        body: Dict[str, Any] = {
            "intent": "CAPTURE",
            "purchase_units": [
                {
                    "reference_id": reference[:256],
                    "custom_id": reference[:127],
                    "invoice_id": reference[:127],
                    "description": (description or "Pagamento ClipForge IA")[:127],
                    "amount": {
                        "currency_code": currency.upper(),
                        "value": f"{round(float(amount), 2):.2f}",
                    },
                }
            ],
            "payment_source": {"paypal": {"experience_context": experience}},
        }
        order = self._request(
            "POST", "/v2/checkout/orders", json_body=body, request_id=reference
        )
        order["approve_url"] = self._approval_link(order)
        return order

    def get_order(self, order_id: str) -> Dict[str, Any]:
        safe_id = quote(str(order_id), safe="")
        return self._request("GET", f"/v2/checkout/orders/{safe_id}")

    def capture_order(
        self, order_id: str, *, request_id: Optional[str] = None
    ) -> Dict[str, Any]:
        safe_id = quote(str(order_id), safe="")
        try:
            return self._request(
                "POST",
                f"/v2/checkout/orders/{safe_id}/capture",
                json_body={},
                request_id=request_id,
            )
        except PayPalError as exc:
            # Retry idempotente: a captura já foi feita, devolve o estado atual.
            if exc.issue == "ORDER_ALREADY_CAPTURED":
                return self.get_order(order_id)
            raise

    # ------------------------------------------------------------------
    # Webhooks: verificação via API oficial (fail closed)
    # ------------------------------------------------------------------
    def verify_webhook_signature(
        self, headers: Mapping[str, str], event: Dict[str, Any]
    ) -> bool:
        if not self.webhook_id or not self.is_configured():
            return False
        required = {
            "auth_algo": headers.get("paypal-auth-algo"),
            "cert_url": headers.get("paypal-cert-url"),
            "transmission_id": headers.get("paypal-transmission-id"),
            "transmission_sig": headers.get("paypal-transmission-sig"),
            "transmission_time": headers.get("paypal-transmission-time"),
        }
        if any(not value for value in required.values()):
            return False
        body = {
            **required,
            "webhook_id": self.webhook_id,
            "webhook_event": event,
        }
        try:
            data = self._request(
                "POST",
                "/v1/notifications/verify-webhook-signature",
                json_body=body,
            )
        except PayPalError as exc:
            logger.warning("Falha ao verificar assinatura do webhook PayPal: %s", exc)
            return False
        return str(data.get("verification_status") or "").upper() == "SUCCESS"


def extract_completed_capture(order: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Devolve a captura concluída de um pedido PayPal (Orders v2), se existir."""
    units = order.get("purchase_units")
    if not isinstance(units, list):
        return None
    for unit in units:
        if not isinstance(unit, dict):
            continue
        payments = unit.get("payments")
        if not isinstance(payments, dict):
            continue
        captures = payments.get("captures")
        if not isinstance(captures, list):
            continue
        for capture in captures:
            if not isinstance(capture, dict):
                continue
            if str(capture.get("status") or "").upper() != "COMPLETED":
                continue
            amount = capture.get("amount")
            if not isinstance(amount, dict):
                continue
            return {
                "id": capture.get("id"),
                "status": "COMPLETED",
                "value": amount.get("value"),
                "currency": amount.get("currency_code"),
            }
    return None


# Instância singleton usada pela aplicação
paypal = PayPalClient()
