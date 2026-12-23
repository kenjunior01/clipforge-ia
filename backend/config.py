# ClipForge IA — Configurações do backend
import json
import os
from typing import Any, Dict, List

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET_KEY = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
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
    def paysuite_payment_links(self) -> Dict[str, Any]:
        raw = (self.PAYSUITE_PAYMENT_LINKS or "").strip()
        if not raw:
            return {}
        try:
            parsed = json.loads(raw)
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}


settings = Settings()


def assert_secret_key_configured() -> None:
    """Falha fechada: em produção não é permitido assinar tokens com a chave padrão."""
    if os.getenv("VERCEL") and settings.SECRET_KEY in ("", DEFAULT_SECRET_KEY):
        raise RuntimeError(
            "SECRET_KEY não configurada. Defina uma chave secreta forte (ex.: openssl rand -base64 32) "
            "nas variáveis de ambiente do projeto."
        )
