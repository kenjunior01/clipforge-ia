# ClipForge IA — Cliente da API Paysuite (M-Pesa / eMola)
# Documentação: https://paysuite.tech/docs
import hashlib
import hmac
from typing import Any, Dict, Optional

import requests

from config import settings


class PaysuiteError(Exception):
    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}


class PaysuiteClient:
    """Cliente HTTP da API Paysuite (https://paysuite.tech/api/v1)."""

    def __init__(self) -> None:
        self.base_url = (settings.PAYSUITE_BASE_URL or "https://paysuite.tech").rstrip("/")
        self.api_token = settings.PAYSUITE_API_TOKEN or ""
        self.webhook_secret = settings.PAYSUITE_WEBHOOK_SECRET or ""
        self.timeout = settings.PAYSUITE_TIMEOUT_SECONDS

    def is_configured(self) -> bool:
        return bool(self.api_token)

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _request(self, method: str, path: str, **kwargs: Any) -> Dict[str, Any]:
        if not self.is_configured():
            raise PaysuiteError("Paysuite não configurado: defina PAYSUITE_API_TOKEN")
        try:
            response = requests.request(
                method,
                f"{self.base_url}{path}",
                headers=self._headers(),
                timeout=self.timeout,
                **kwargs,
            )
        except requests.RequestException as exc:
            raise PaysuiteError(f"Falha de comunicação com Paysuite: {exc}") from exc

        try:
            payload = response.json()
        except ValueError:
            payload = {}

        if response.status_code >= 400:
            message = payload.get("message") if isinstance(payload, dict) else None
            raise PaysuiteError(
                message or f"Paysuite respondeu {response.status_code}",
                status_code=response.status_code,
                payload=payload if isinstance(payload, dict) else {},
            )
        return payload if isinstance(payload, dict) else {}

    # ------------------------------------------------------------------
    # Payment requests (checkout M-Pesa / eMola)
    # ------------------------------------------------------------------
    def create_payment(
        self,
        *,
        amount_mzn: float,
        reference: str,
        method: str,
        description: Optional[str] = None,
        return_url: Optional[str] = None,
        webhook_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {
            "amount": round(float(amount_mzn), 2),
            "reference": reference,
            "description": (description or "Pagamento ClipForge IA")[:120],
            "method": method,
        }
        if return_url:
            body["return_url"] = return_url
        if webhook_url:
            body["webhook_url"] = webhook_url
        data = self._request("POST", "/api/v1/payments", json=body)
        return data.get("data") or {}

    def get_payment(self, payment_id: str) -> Dict[str, Any]:
        data = self._request("GET", f"/api/v1/payments/{payment_id}")
        return data.get("data") or {}

    def list_payments(self, page: int = 1, limit: int = 20) -> Dict[str, Any]:
        return self._request(
            "GET", "/api/v1/payments", params={"page": page, "limit": min(limit, 100)}
        )

    # ------------------------------------------------------------------
    # Payment links (dashboard: paysuite.tech/dashboard/payment-links)
    # ------------------------------------------------------------------
    def create_payment_link(
        self,
        *,
        title: str,
        amount_mzn: Optional[float] = None,
        amount_mode: str = "fixed",
        method: Optional[str] = None,
        description: Optional[str] = None,
        return_url: Optional[str] = None,
        is_active: bool = True,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {
            "title": title[:120],
            "amount_mode": amount_mode,
            "is_active": is_active,
        }
        if amount_mzn is not None:
            body["amount"] = round(float(amount_mzn), 2)
        if description:
            body["description"] = description[:200]
        if method:
            body["method"] = method
        if return_url:
            body["return_url"] = return_url
        data = self._request("POST", "/api/v1/payment-links", json=body)
        return data.get("data") or {}

    def get_payment_link(self, link_id: str) -> Dict[str, Any]:
        data = self._request("GET", f"/api/v1/payment-links/{link_id}")
        return data.get("data") or {}

    # ------------------------------------------------------------------
    # Webhooks: header X-Signature = HMAC-SHA256 hex do corpo bruto
    # ------------------------------------------------------------------
    def verify_webhook_signature(self, payload: bytes, signature: Optional[str]) -> bool:
        if not self.webhook_secret or not signature:
            return False
        expected = hmac.new(
            self.webhook_secret.encode("utf-8"), payload, hashlib.sha256
        ).hexdigest()
        provided = signature.strip().lower()
        if provided.startswith("sha256="):
            provided = provided[len("sha256=") :]
        return hmac.compare_digest(expected, provided)


# Instância singleton usada pela aplicação
paysuite = PaysuiteClient()
