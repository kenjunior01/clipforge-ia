from helpers import register_and_login


def test_health_root_and_docs_hidden(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    root = client.get("/")
    assert root.status_code == 200
    assert "text/html" in root.headers["content-type"]
    assert "ClipForge IA" in root.text
    assert 'id="app-screen"' in root.text
    assert root.headers.get("x-content-type-options") == "nosniff"
    # Plataforma internacional: sem referências locais nem documentação técnica exposta.
    assert "/docs" not in root.text
    assert "Paysuite" not in root.text
    assert "M-Pesa" not in root.text
    assert "Maputo" not in root.text
    assert "PayPal" in root.text
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_success_page_renders(client):
    page = client.get("/pagamento/sucesso")
    assert page.status_code == 200
    assert "Pagamento recebido" in page.text


def test_register_grants_welcome_credits_and_login(client):
    headers = register_and_login(client)
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    body = me.json()
    assert body["plan"] == "free"
    assert body["email"] == "ana@example.com"

    balance = client.get("/credits/balance", headers=headers).json()
    assert balance["balance"] == 10

    tx = client.get("/credits/transactions", headers=headers).json()
    assert len(tx) == 1
    assert tx[0]["type"] == "bonus"
    assert tx[0]["amount"] == 10


def test_duplicate_email_is_case_insensitive(client):
    register_and_login(client, email="ana@example.com")
    resp = client.post(
        "/auth/register",
        json={"email": "ANA@Example.com", "password": "senha123"},
    )
    assert resp.status_code == 400


def test_login_rejects_wrong_password(client):
    register_and_login(client)
    resp = client.post(
        "/auth/token", json={"email": "ana@example.com", "password": "errada123"}
    )
    assert resp.status_code == 401


def test_password_longer_than_bcrypt_limit_is_rejected(client):
    resp = client.post(
        "/auth/register",
        json={"email": "longa@example.com", "password": "á" * 40},
    )
    assert resp.status_code == 400


def test_protected_routes_require_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/credits/balance").status_code == 401
    assert client.get("/payments/me").status_code == 401
    assert client.post("/videos", json={"video_subject": "x"}).status_code == 401
    assert client.get("/users/me/stats").status_code == 401


def test_invalid_token_is_rejected(client):
    resp = client.get("/auth/me", headers={"Authorization": "Bearer invalido"})
    assert resp.status_code == 401


def test_plans_catalog(client):
    plans = client.get("/plans").json()
    by_id = {p["id"]: p for p in plans}
    assert set(by_id) == {"free", "starter", "pro", "business"}
    assert by_id["starter"]["price_mzn"] == 150
    assert by_id["starter"]["monthly_credits"] == 30
    assert by_id["business"]["videos_per_month"] == -1
