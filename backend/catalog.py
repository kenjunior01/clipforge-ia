# ClipForge IA — Catálogo de planos e pacotes (fonte única de preços no servidor)
from typing import Any, Dict

from credits_schema import CREDIT_PACKAGES
from models import Plan

SUBSCRIPTION_DURATION_DAYS = 30
WELCOME_BONUS_CREDITS = 10
PURCHASABLE_METHODS = ("mpesa", "emola")

# Créditos mensais concedidos ao ativar cada plano:
# Starter: 30 créditos (1 por vídeo = 30 vídeos/mês)
# Pro: 100 créditos (1 por vídeo = 100 vídeos/mês)
# Business: vídeos ilimitados sem consumir créditos
PLAN_CATALOG: Dict[Plan, Dict[str, Any]] = {
    Plan.FREE: {
        "name": "Grátis",
        "price_mzn": 0,
        "videos_per_month": 5,
        "max_duration_seconds": 60,
        "monthly_credits": 0,
        "features": ["roteiro_ia", "legendas", "musica_fundo"],
    },
    Plan.STARTER: {
        "name": "Starter",
        "price_mzn": 150,
        "videos_per_month": 30,
        "max_duration_seconds": 120,
        "monthly_credits": 30,
        "features": [
            "roteiro_ia",
            "legendas",
            "musica_fundo",
            "sem_marca_dagua",
            "upload_imagens",
        ],
    },
    Plan.PRO: {
        "name": "Pro",
        "price_mzn": 350,
        "videos_per_month": 100,
        "max_duration_seconds": 300,
        "monthly_credits": 100,
        "features": [
            "roteiro_ia",
            "legendas",
            "musica_fundo",
            "sem_marca_dagua",
            "upload_imagens",
            "publicacao_auto",
            "suporte_prioritario",
        ],
    },
    Plan.BUSINESS: {
        "name": "Business",
        "price_mzn": 750,
        "videos_per_month": -1,
        "max_duration_seconds": 600,
        "monthly_credits": 0,
        "features": [
            "roteiro_ia",
            "legendas",
            "musica_fundo",
            "sem_marca_dagua",
            "upload_imagens",
            "publicacao_auto",
            "suporte_prioritario",
            "api_acesso",
            "multi_usuario",
        ],
    },
}

CREDIT_PACKAGE_CATALOG: Dict[Any, Dict[str, Any]] = {
    pkg.id: {
        "name": pkg.name,
        "credits": pkg.credits,
        "price_mzn": pkg.price_mzn,
        "price_usd": pkg.price_usd,
    }
    for pkg in CREDIT_PACKAGES
}
