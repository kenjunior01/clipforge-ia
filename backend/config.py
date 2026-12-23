# ClipForge IA — Configurações do backend
import json
import os
from typing import Any, Dict, List

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET_KEY = "change-me-in-production"

# Link de pagamento alojado na Paysuite para a assinatura Pro (350 MT).
# Pode ser substituído/ampliado via PAYSUITE_PAYMENT_LINKS (JSON).
DEFAULT_HOSTED_PAYMENT_LINKS: Dict[str, Any] = {
    "pro": "https://paysuite.tech/l/k0h9kj54dfx4",
}


class Settings(BaseSettings):
    # O .env local tem prioridade nos defaults de desenvolvimento; o ficheiro do
    # projeto (../.env.development.local) traz as credenciais das integrações
    # Neon / AI Gateway injetadas pela Vercel no preview.
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env.development.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    APP_NAME: str = "ClipForge IA"
    APP_VERSION: str = "1.1.0"
    DEBUG: bool = False
    SECRET_KEY: str = DEFAULT_SECRET_KEY
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 dias

    # URLs públicas usadas no webhook e no redirecionamento após o pagamento.
    # Ex.: PUBLIC_BASE_URL=https://clipforge-ia.vercel.app
    PUBLIC_BASE_URL: str = ""
    # Ex.: FRONTEND_URL=https://app.clipforge.co.mz (padrão: PUBLIC_BASE_URL)
    FRONTEND_URL: str = ""

    # --- Banco de dados ---
    # A integração Neon injeta DATABASE_URL / POSTGRES_URL automaticamente.
    DATABASE_URL: str = Field(
        default="sqlite:///./clipforge.db",
        validation_alias=AliasChoices(
            "DATABASE_URL", "POSTGRES_URL", "NEON_DATABASE_URL"
        ),
    )

    # --- Redis (fila de tarefas do worker, opcional) ---
    REDIS_URL: str = "redis://localhost:6379/0"

    # --- Paysuite (pagamentos M-Pesa / eMola) ---
    # Token da API: https://paysuite.tech/dashboard (API Keys)
    PAYSUITE_API_TOKEN: str = ""
    PAYSUITE_BASE_URL: str = "https://paysuite.tech"
    # Segredo do webhook: https://paysuite.tech/dashboard/webhooks
    PAYSUITE_WEBHOOK_SECRET: str = ""
    PAYSUITE_TIMEOUT_SECONDS: float = 20.0
    # Links de pagamento estáticos criados no dashboard
    # (https://paysuite.tech/dashboard/payment-links).
    # JSON opcional, ex.: {"mpesa": "https://paysuite.tech/l/abc", "emola": "https://paysuite.tech/l/def"}
    # ou {"starter": {"mpesa": "...", "emola": "..."}, "pack_10": {"mpesa": "..."}}
    PAYSUITE_PAYMENT_LINKS: str = ""

    # --- PayPal (pagamentos internacionais em USD — apenas subscrições) ---
    # Credenciais da app REST: https://developer.paypal.com/dashboard/applications
    PAYPAL_CLIENT_ID: str = ""
    PAYPAL_CLIENT_SECRET: str = ""
    # "live", "sandbox" ou "auto" (deteta automaticamente qual aceita as credenciais)
    PAYPAL_MODE: str = "auto"
    # ID do webhook: https://developer.paypal.com/dashboard/webhooks
    # URL do webhook a registar: https://SEU-BACKEND/webhook/paypal
    PAYPAL_WEBHOOK_ID: str = ""
    # Override opcional da API (proxy interno ou testes). Vazio usa sandbox/live.
    PAYPAL_API_BASE_URL: str = ""
    PAYPAL_TIMEOUT_SECONDS: float = 20.0

    # --- Vercel AI Gateway (geração de roteiros com IA) ---
    # No preview e na Vercel a autenticação é automática via token OIDC.
    AI_GATEWAY_BASE_URL: str = "https://ai-gateway.vercel.sh/v1"
    AI_GATEWAY_API_KEY: str = ""
    AI_GATEWAY_MODEL: str = "openai/gpt-4o-mini"
    AI_GATEWAY_TIMEOUT_SECONDS: float = 20.0
    VERCEL_OIDC_TOKEN: str = ""

    # --- NVIDIA API (NIM, compatível com OpenAI) — alternativa de geração de roteiros ---
    # Chave em https://build.nvidia.com (nvapi-...). Modelo precisa estar disponível na conta.
    NVIDIA_API_KEY: str = ""
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    NVIDIA_MODEL: str = "qwen/qwen4-35b-a3b"
    NVIDIA_TIMEOUT_SECONDS: float = 50.0

    # --- Bancos de imagens/vídeos gratuitos (recursos visuais para os vídeos) ---
    # Pexels e Pixabay são opcionais; Openverse e Wikimedia Commons funcionam sem chave.
    PEXELS_API_KEY: str = ""
    PIXABAY_API_KEY: str = ""
    MEDIA_TIMEOUT_SECONDS: float = 10.0

    # --- Segurança interna (worker -> API) ---
    INTERNAL_API_KEY: str = ""

    # --- CORS (lista separada por vírgulas) ---
    CORS_ORIGINS: str = "http://localhost:8080,http://127.0.0.1:8080"

    @property
    def database_url(self) -> str:
        url = (self.DATABASE_URL or "").strip()
        if url.startswith("postgres://"):
            url = "postgresql+psycopg2://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://") :]
        return url

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def paypal_api_base_url(self) -> str:
        override = (self.PAYPAL_API_BASE_URL or "").strip().rstrip("/")
        if override:
            return override
        if (self.PAYPAL_MODE or "").strip().lower() == "live":
            return "https://api-m.paypal.com"
        return "https://api-m.sandbox.paypal.com"

    @property
    def paysuite_payment_links(self) -> Dict[str, Any]:
        merged: Dict[str, Any] = dict(DEFAULT_HOSTED_PAYMENT_LINKS)
        raw = (self.PAYSUITE_PAYMENT_LINKS or "").strip()
        if raw:
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = None
            if isinstance(parsed, dict):
                merged.update(parsed)
        return merged


settings = Settings()


def assert_secret_key_configured() -> None:
    """Falha fechada: em produção não é permitido assinar tokens com a chave padrão."""
    if os.getenv("VERCEL") and settings.SECRET_KEY in ("", DEFAULT_SECRET_KEY):
        raise RuntimeError(
            "SECRET_KEY não configurada. Defina uma chave secreta forte (ex.: openssl rand -base64 32) "
            "nas variáveis de ambiente do projeto."
        )
