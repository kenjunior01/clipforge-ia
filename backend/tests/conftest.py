import os
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Variáveis de ambiente precisam existir ANTES do import de main/config.
_TMP_DB = Path(tempfile.mkdtemp(prefix="clipforge-tests-")) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB}"
os.environ["SECRET_KEY"] = "unit-test-secret-key-0123456789abcdef"
os.environ["PAYSUITE_API_TOKEN"] = "test-paysuite-token"
os.environ["PAYSUITE_BASE_URL"] = "https://paysuite.test"
os.environ["PAYSUITE_WEBHOOK_SECRET"] = "test-webhook-secret"
os.environ["PAYSUITE_PAYMENT_LINKS"] = ""
os.environ["PAYPAL_CLIENT_ID"] = "test-paypal-client"
os.environ["PAYPAL_CLIENT_SECRET"] = "test-paypal-secret"
os.environ["PAYPAL_WEBHOOK_ID"] = "test-paypal-webhook"
os.environ["PAYPAL_MODE"] = "sandbox"
os.environ["PAYPAL_API_BASE_URL"] = "https://paypal.test"
os.environ["AI_GATEWAY_API_KEY"] = "test-ai-gateway-key"
os.environ["AI_GATEWAY_BASE_URL"] = "https://ai-gateway.test/v1"
os.environ["NVIDIA_API_KEY"] = ""
os.environ["PEXELS_API_KEY"] = ""
os.environ["PIXABAY_API_KEY"] = ""
os.environ["INTERNAL_API_KEY"] = "test-internal-key"
os.environ["PUBLIC_BASE_URL"] = "https://api.clipforge.test"
os.environ["FRONTEND_URL"] = ""
os.environ["DEBUG"] = "true"
os.environ.pop("VERCEL", None)

from fastapi.testclient import TestClient  # noqa: E402

import database  # noqa: E402
import main  # noqa: E402
from payments import paysuite  # noqa: E402
from paypal import paypal  # noqa: E402

from helpers import FakePayPal, FakePaysuite  # noqa: E402

WEBHOOK_SECRET = "test-webhook-secret"


@pytest.fixture(autouse=True)
def reset_database():
    database.Base.metadata.drop_all(bind=database.engine)
    database.Base.metadata.create_all(bind=database.engine)
    yield


@pytest.fixture
def client():
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture
def fake_paysuite(monkeypatch):
    fake = FakePaysuite(paysuite)
    fake.install(monkeypatch)
    return fake


@pytest.fixture
def fake_paypal(monkeypatch):
    fake = FakePayPal(paypal)
    fake.install(monkeypatch)
    return fake
