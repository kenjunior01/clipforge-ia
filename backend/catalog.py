# ClipForge IA — Catálogo de planos e pacotes (fonte única de preços no servidor)
from typing import Any, Dict, Optional

from credits_schema import CREDIT_PACKAGES
from models import Plan

SUBSCRIPTION_DURATION_DAYS = 30
WELCOME_BONUS_CREDITS = 10
# M-Pesa / e-Mola passam pela API Paysuite; "link" usa um link de pagamento
# alojado na Paysuite; PayPal cobra em USD (preços price_usd).
PAYSUITE_METHODS = ("mpesa", "emola")
PAYSUITE_LINK_METHOD = "link"
PAYPAL_METHOD = "paypal"
PURCHASABLE_METHODS = PAYSUITE_METHODS + (PAYPAL_METHOD, PAYSUITE_LINK_METHOD)
# Métodos expostos na plataforma internacional: apenas PayPal (subscrições).
PUBLIC_PAYMENT_METHODS = (PAYPAL_METHOD,)


def find_hosted_link(
    links: Dict[str, Any], *, key: str, method: Optional[str] = None
) -> Optional[str]:
    """Devolve o link Paysuite alojado configurado para um plano/pacote.

    Só são aceites entradas indexadas pelo id do item (ex.: {"pro": "https://..."}),
    porque o valor fixo do link tem de corresponder ao preço do catálogo. Entradas
    antigas por método ({"mpesa": "..."}) continuam a ser mostradas no painel, mas
    não são usadas para criar checkouts.
    """

    def _clean(value: Any) -> Optional[str]:
        if isinstance(value, str):
            cleaned = value.strip()
            if cleaned.startswith(("https://", "http://")):
                return cleaned
        return None

    if not isinstance(links, dict):
        return None
    entry = links.get(key)
    direct = _clean(entry)
    if direct:
        return direct
    if isinstance(entry, dict):
        for candidate in (method, PAYSUITE_LINK_METHOD, "paysuite", "default"):
            found = _clean(entry.get(candidate)) if candidate else None
            if found:
                return found
        for value in entry.values():
            found = _clean(value)
            if found:
                return found
    return None

# Créditos mensais concedidos ao ativar cada plano:
# Starter: 30 créditos (1 por vídeo = 30 vídeos/mês)
# Pro: 100 créditos (1 por vídeo = 100 vídeos/mês)
# Business: vídeos ilimitados sem consumir créditos
PLAN_CATALOG: Dict[Plan, Dict[str, Any]] = {
    Plan.FREE: {
        "name": "Grátis",
        "price_mzn": 0,
        "price_usd": 0,
        "videos_per_month": 5,
        "max_duration_seconds": 60,
        "monthly_credits": 0,
        "features": ["roteiro_ia", "legendas", "musica_fundo"],
    },
    Plan.STARTER: {
        "name": "Starter",
        "price_mzn": 150,
        "price_usd": 2.40,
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
        "price_usd": 5.60,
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
        "price_usd": 12.00,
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
