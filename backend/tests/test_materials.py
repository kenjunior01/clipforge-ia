import pytest

import materials as materials_service
from config import settings
from helpers import register_and_login


class _FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


@pytest.fixture(autouse=True)
def clear_material_cache():
    materials_service._CACHE.clear()
    yield
    materials_service._CACHE.clear()


def test_materials_search_requires_auth(client):
    resp = client.get("/materials/search", params={"query": "city"})
    assert resp.status_code == 401


def test_materials_search_returns_free_images_without_keys(client, monkeypatch):
    headers = register_and_login(client)

    def fake_get(url, params=None, headers=None, timeout=None, **kwargs):
        if "openverse" in url:
            return _FakeResponse(
                200,
                {
                    "results": [
                        {
                            "id": "ov1",
                            "title": "City night",
                            "url": "https://cdn.openverse.test/1.jpg",
                            "thumbnail": "https://cdn.openverse.test/1-thumb.jpg",
                            "creator": "Ana",
                            "license": "by",
                            "license_version": "4.0",
                            "foreign_landing_url": "https://openverse.test/1",
                            "width": 1200,
                            "height": 800,
                        }
                    ]
                },
            )
        if "wikimedia" in url:
            return _FakeResponse(
                200,
                {
                    "query": {
                        "pages": {
                            "9": {
                                "pageid": 9,
                                "title": "File:City.jpg",
                                "imageinfo": [
                                    {
                                        "mime": "image/jpeg",
                                        "url": "https://upload.wikimedia.test/city.jpg",
                                        "thumburl": "https://upload.wikimedia.test/thumb.jpg",
                                        "descriptionurl": "https://commons.wikimedia.test/wiki/File:City.jpg",
                                        "width": 800,
                                        "height": 600,
                                        "extmetadata": {
                                            "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                            "Artist": {"value": "<a href='#'>Bruno</a>"},
                                        },
                                    }
                                ],
                            }
                        }
                    }
                },
            )
        raise AssertionError("URL inesperado: " + url)

    monkeypatch.setattr(materials_service.requests, "get", fake_get)
    resp = client.get(
        "/materials/search", params={"query": "city", "count": 4}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    providers = [item["provider"] for item in body["results"]]
    assert "openverse" in providers and "wikimedia" in providers
    wikimedia = [item for item in body["results"] if item["provider"] == "wikimedia"][0]
    assert wikimedia["author"] == "Bruno"
    assert wikimedia["license"] == "CC BY-SA 4.0"
    assert body["video_available"] is False


def test_materials_search_uses_pexels_for_videos_when_configured(client, monkeypatch):
    headers = register_and_login(client)
    monkeypatch.setattr(settings, "PEXELS_API_KEY", "test-pexels-key")
    seen = []

    def fake_get(url, params=None, headers=None, timeout=None, **kwargs):
        seen.append(url)
        assert headers["Authorization"] == "test-pexels-key"
        if url.endswith("/videos/search"):
            return _FakeResponse(
                200,
                {
                    "videos": [
                        {
                            "id": 77,
                            "width": 1080,
                            "height": 1920,
                            "duration": 12,
                            "image": "https://images.pexels.test/77.jpg",
                            "url": "https://www.pexels.test/video/77",
                            "user": {"name": "Carlos"},
                            "video_files": [
                                {
                                    "file_type": "video/mp4",
                                    "width": 1280,
                                    "link": "https://videos.pexels.test/77-hd.mp4",
                                },
                                {
                                    "file_type": "video/mp4",
                                    "width": 640,
                                    "link": "https://videos.pexels.test/77-sd.mp4",
                                },
                            ],
                        }
                    ]
                },
            )
        raise AssertionError("URL inesperado: " + url)

    monkeypatch.setattr(materials_service.requests, "get", fake_get)
    resp = client.get(
        "/materials/search",
        params={"query": "cidade", "media_type": "video", "count": 3},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["video_available"] is True
    assert len(body["results"]) == 1
    item = body["results"][0]
    assert item["media_type"] == "video"
    assert item["url"] == "https://videos.pexels.test/77-hd.mp4"
    assert item["preview_url"] == "https://images.pexels.test/77.jpg"
    assert "https://api.pexels.com/videos/search" in seen


def test_materials_search_validates_query(client):
    headers = register_and_login(client)
    resp = client.get("/materials/search", params={"query": "a"}, headers=headers)
    assert resp.status_code == 400
