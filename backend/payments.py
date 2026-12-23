# ClipForge IA — Integração Paysuite (M-Pesa / eMola)
import requests
from typing import Optional, Dict, Any
from .config import settings


class PaysuiteClient:
    """Cliente para a API do Paysuite — pagamentos móveis (M-Pesa, eMola, etc.)."""

    def __init__(self):
        self.api_key = settings.PAYSUITE_API_KEY
        self.api_secret = settings.PAYSUITE_API_SECRET
        self.base_url = settings.PAYSUITE_BASE_URL.rstrip("/")
        self.webhook_secret = settings.PAYSUITE_WEBHOOK_SECRET

    def _headers(self, idempotency_key: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Api-Secret": self.api_secret,
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def create_payment(
        self,
        amount_mzn: float,
        operator: str,
        phone: str,
        reference: str,
        description: Optional[str] = None,
        callback_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Cria uma solicitação de pagamento móvel no Paysuite.

        operator: "m-pesa" ou "emola"
        phone: número com código do país, ex: +258821234567
        reference: referência única do pagamento
        """
        payload = {
            "amount": amount_mzn,
            "currency": "MZN",
            "operator": operator,
            "phone": phone,
            "reference": reference,
            "description": description or "Pagamento ClipForge IA",
            "callback_url": callback_url,
        }
        resp = requests.post(
            f"{self.base_url}/v1/payments/mobile",
            json=payload,
            headers=self._headers(),
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()

    def check_payment_status(self, paysuite_reference: str) -> Dict[str, Any]:
        """Consulta o status de um pagamento pelo ID do Paysuite."""
        resp = requests.get(
            f"{self.base_url}/v1/payments/{paysuite_reference}",
            headers=self._headers(),
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()

    def verify_webhook_signature(self, payload: bytes, signature: str) -> bool:
        """Verifica a assinatura do webhook do Paysuite (HMAC SHA256)."""
        import hmac
        import hashlib

        expected = hmac.new(
            self.webhook_secret.encode("utf-8"), payload, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature)


# Instância singleton
paysuite = PaysuiteClient()