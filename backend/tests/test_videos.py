from config import settings
from helpers import post_webhook, register_and_login


def test_create_video_consumes_plan_quota_and_credits(client):
    headers = register_and_login(client)
    resp = client.post(
        "/videos",
        json={"video_subject": "Como poupar energia", "video_script": "Roteiro..."},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    task = resp.json()
    assert task["status"] == "pending"
    assert task["task_id"]

    assert client.get("/credits/balance", headers=headers).json()["balance"] == 8
    stats = client.get("/users/me/stats", headers=headers).json()
    assert stats["videos_this_month"] == 1
    assert stats["total_videos"] == 1

    fetched = client.get(f"/videos/{task['task_id']}", headers=headers)
    assert fetched.status_code == 200
    listed = client.get("/users/me/videos", headers=headers).json()
    assert len(listed) == 1


def test_create_video_requires_subject_or_script(client):
    headers = register_and_login(client)

    empty = client.post("/videos", json={}, headers=headers)
    assert empty.status_code == 400
    assert "tema" in empty.json()["detail"].lower()

    blank = client.post(
        "/videos", json={"video_subject": "   ", "video_script": "  "}, headers=headers
    )
    assert blank.status_code == 400

    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10
    assert client.get("/users/me/stats", headers=headers).json()["videos_this_month"] == 0


def test_failed_task_refunds_credits_and_quota_once(client):
    headers = register_and_login(client)
    task = client.post(
        "/videos", json={"video_subject": "Que vai falhar"}, headers=headers
    ).json()
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 8

    internal = {"X-Internal-API-Key": "test-internal-key"}
    url = f"/internal/tasks/{task['task_id']}/status"
    failed = client.post(
        url,
        json={"status": "failed", "error_message": "Erro de renderização"},
        headers=internal,
    )
    assert failed.status_code == 200, failed.text
    assert failed.json()["status"] == "failed"

    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10
    assert client.get("/users/me/stats", headers=headers).json()["videos_this_month"] == 0
    transactions = client.get("/credits/transactions", headers=headers).json()
    assert transactions[0]["type"] == "refund"
    assert transactions[0]["amount"] == 2

    # Repetir o evento de falha não estorna duas vezes.
    again = client.post(
        url, json={"status": "failed"}, headers=internal
    )
    assert again.status_code == 200
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10
    refunds = [
        tx
        for tx in client.get("/credits/transactions", headers=headers).json()
        if tx["type"] == "refund"
    ]
    assert len(refunds) == 1


def test_free_plan_blocks_after_quota_or_credits_are_spent(client):
    headers = register_and_login(client)
    for _ in range(5):
        resp = client.post(
            "/videos", json={"video_subject": "Teste"}, headers=headers
        )
        assert resp.status_code == 200, resp.text
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 0

    blocked = client.post("/videos", json={"video_subject": "Teste"}, headers=headers)
    assert blocked.status_code == 402
    assert client.get("/users/me/stats", headers=headers).json()["videos_this_month"] == 5


def test_business_plan_has_unlimited_videos_without_credits(client, fake_paysuite):
    headers = register_and_login(client)
    checkout = client.post(
        "/payments/checkout",
        json={"purpose": "subscription", "plan": "business", "method": "mpesa"},
        headers=headers,
    ).json()
    assert checkout["amount_mzn"] == 750
    event = {
        "event": "payment.success",
        "data": {
            "id": checkout["paysuite_payment_id"],
            "amount": 750,
            "reference": checkout["reference"],
        },
    }
    assert post_webhook(client, event).json()["detail"] == "fulfilled"

    for _ in range(6):
        resp = client.post(
            "/videos", json={"video_subject": "Institucional"}, headers=headers
        )
        assert resp.status_code == 200, resp.text
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10


def test_videos_are_scoped_to_owner(client):
    headers_a = register_and_login(client, email="ana@example.com")
    headers_b = register_and_login(client, email="bruno@example.com")
    task = client.post(
        "/videos", json={"video_subject": "Meu vídeo"}, headers=headers_a
    ).json()

    assert client.get(f"/videos/{task['task_id']}", headers=headers_b).status_code == 404
    assert client.delete(f"/videos/{task['task_id']}", headers=headers_b).status_code == 404
    assert client.delete(f"/videos/{task['task_id']}", headers=headers_a).status_code == 200
    assert client.get(f"/videos/{task['task_id']}", headers=headers_a).status_code == 404


def test_batch_csv_creates_tasks_and_charges_credits(client):
    headers = register_and_login(client)
    csv_content = (
        "video_subject,video_script,aspect_ratio\n"
        'Primeiro tema,"Roteiro 1",9:16\n'
        'Segundo tema,"Roteiro 2",16:9\n'
    )
    resp = client.post(
        "/videos/batch",
        files={"file": ("lote.csv", csv_content.encode(), "text/csv")},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] == 2
    assert body["succeeded"] == 2
    assert body["failed"] == 0
    assert all(r["status"] == "pending" for r in body["results"])
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 6


def test_batch_csv_rejects_invalid_and_oversized_files(client):
    headers = register_and_login(client)

    no_column = client.post(
        "/videos/batch",
        files={"file": ("lote.csv", b"titulo\nA\n", "text/csv")},
        headers=headers,
    )
    assert no_column.status_code == 400

    too_many_rows = "video_subject\n" + "\n".join(f"Tema {i}" for i in range(101)) + "\n"
    too_big = client.post(
        "/videos/batch",
        files={"file": ("lote.csv", too_many_rows.encode(), "text/csv")},
        headers=headers,
    )
    assert too_big.status_code == 400

    huge = b"video_subject\n" + b"a" * (1_000_001)
    rejected = client.post(
        "/videos/batch",
        files={"file": ("lote.csv", huge, "text/csv")},
        headers=headers,
    )
    assert rejected.status_code == 413


def test_batch_requires_auth(client):
    resp = client.post(
        "/videos/batch",
        files={"file": ("lote.csv", b"video_subject\nTema\n", "text/csv")},
    )
    assert resp.status_code == 401


def test_internal_task_status_requires_key(client):
    headers = register_and_login(client)
    task = client.post(
        "/videos", json={"video_subject": "Worker"}, headers=headers
    ).json()

    payload = {"status": "completed", "progress": 100, "video_url": "https://cdn.test/v.mp4"}
    url = f"/internal/tasks/{task['task_id']}/status"

    assert client.post(url, json=payload).status_code == 401
    assert (
        client.post(url, json=payload, headers={"X-Internal-API-Key": "errada"}).status_code
        == 401
    )

    ok = client.post(url, json=payload, headers={"X-Internal-API-Key": "test-internal-key"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "completed"
    assert ok.json()["video_url"] == "https://cdn.test/v.mp4"

    missing = client.post(
        "/internal/tasks/nao-existe/status",
        json=payload,
        headers={"X-Internal-API-Key": "test-internal-key"},
    )
    assert missing.status_code == 404


def test_internal_endpoint_disabled_without_configured_key(client, monkeypatch):
    monkeypatch.setattr(settings, "INTERNAL_API_KEY", "")
    resp = client.post(
        "/internal/tasks/qualquer/status",
        json={"status": "completed"},
        headers={"X-Internal-API-Key": "qualquer"},
    )
    assert resp.status_code == 503


def test_templates_endpoints(client):
    headers = register_and_login(client)
    templates = client.get("/templates/scripts")
    assert templates.status_code == 200
    template_list = templates.json()
    assert len(template_list) > 0

    applied = client.post(
        "/templates/scripts/apply",
        json={"template_id": template_list[0]["id"], "custom_subject": "Café em Maputo"},
        headers=headers,
    )
    assert applied.status_code == 200, applied.text
    assert applied.json()["subject"] == "Café em Maputo"
    assert applied.json()["script"]

    missing = client.post(
        "/templates/scripts/apply",
        json={"template_id": "nao-existe", "custom_subject": "x"},
        headers=headers,
    )
    assert missing.status_code == 404


def test_create_video_persists_selected_materials(client):
    headers = register_and_login(client)
    material = {
        "id": "openverse-1",
        "provider": "openverse",
        "media_type": "image",
        "title": "Cidade ao anoitecer",
        "preview_url": "https://cdn.example.com/thumb.jpg",
        "url": "https://cdn.example.com/full.jpg",
        "page_url": "https://openverse.example.com/item/1",
        "author": "Ana",
        "license": "CC BY 4.0",
        "width": 1200,
        "height": 800,
    }
    resp = client.post(
        "/videos",
        json={"video_subject": "Cidade inteligente", "materials": [material]},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    task = resp.json()
    assert len(task["materials"]) == 1
    assert task["materials"][0]["provider"] == "openverse"
    assert task["materials"][0]["url"] == "https://cdn.example.com/full.jpg"

    listed = client.get("/users/me/videos", headers=headers).json()
    assert listed[0]["materials"][0]["preview_url"] == "https://cdn.example.com/thumb.jpg"


def test_create_video_rejects_invalid_material_url(client):
    headers = register_and_login(client)
    resp = client.post(
        "/videos",
        json={
            "video_subject": "Teste",
            "materials": [
                {
                    "preview_url": "javascript:alert(1)",
                    "url": "https://cdn.example.com/a.jpg",
                }
            ],
        },
        headers=headers,
    )
    assert resp.status_code == 422
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10
