# ClipForge IA — Configurações do backend
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # --- App ---
    APP_NAME: str = "ClipForge IA"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 dias

    # --- Banco de dados ---
    DATABASE_URL: str = "sqlite:///./clipforge.db"  # SQLite para dev; PostgreSQL em prod

    # --- Redis (fila de tarefas) ---
    REDIS_URL: str = "redis://localhost:6379/0"

    # --- Paysuite (pagamentos M-Pesa / eMola) ---
    PAYSUITE_API_KEY: str = ""
    PAYSUITE_API_SECRET: str = ""
    PAYSUITE_BASE_URL: str = "https://api.paysuite.co"
    PAYSUITE_WEBHOOK_SECRET: str = ""

    # --- CORS ---
    CORS_ORIGINS: List[str] = ["http://localhost:8080", "http://127.0.0.1:8080"]

    # --- Limites por plano ---
    PLAN_FREE_VIDEOS_PER_MONTH: int = 5
    PLAN_FREE_MAX_DURATION: int = 60
    PLAN_STARTER_PRICE_MZN: int = 150
    PLAN_STARTER_VIDEOS_PER_MONTH: int = 30
    PLAN_STARTER_MAX_DURATION: int = 120
    PLAN_PRO_PRICE_MZN: int = 350
    PLAN_PRO_VIDEOS_PER_MONTH: int = 100
    PLAN_PRO_MAX_DURATION: int = 300
    PLAN_BUSINESS_PRICE_MZN: int = 750
    PLAN_BUSINESS_VIDEOS_PER_MONTH: int = -1  # ilimitado
    PLAN_BUSINESS_MAX_DURATION: int = 600

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()