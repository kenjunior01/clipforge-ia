# ClipForge IA — Busca de recursos visuais gratuitos (Pexels, Pixabay, Openverse, Wikimedia)
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

from config import settings

logger = logging.getLogger("clipforge.materials")

USER_AGENT = "ClipForgeIA/1.1 (stock media search)"
CACHE_TTL_SECONDS = 300
CACHE_MAX_ENTRIES = 128

_CACHE: Dict[Tuple[str, str, int], Tuple[float, Dict[str, Any]]] = {}
_CACHE_LOCK = threading.Lock()


def _http_url(value: Any) -> str:
    text = str(value or "").strip()
    if text.lower().startswith(("https://", "http://")):
        return text[:1000]
    return ""


def _short(value: Any, limit: int) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def _strip_html(value: Any) -> str:
    return _short(re.sub(r"<[^>]+>", "", str(value or "")), 120)


def _to_int(value: Any) -> Optional[int]:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def _clean_artist(value: Any) -> str:
    return _strip_html(value)


# ---------------------------------------------------------------------------
# Provedores
# ---------------------------------------------------------------------------
def _search_pexels_images(query: str, count: int, timeout: float) -> List[Dict[str, Any]]:
    api_key = (settings.PEXELS_API_KEY or "").strip()
    if not api_key:
        return []
    response = requests.get(
        "https://api.pexels.com/v1/search",
        params={"query": query, "per_page": min(count, 20), "page": 1},
        headers={"Authorization": api_key, "User-Agent": USER_AGENT},
        timeout=timeout,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Pexels respondeu {response.status_code}")
    payload = response.json()
    results: List[Dict[str, Any]] = []
    for photo in payload.get("photos", [])[:count]:
        src = photo.get("src") if isinstance(photo.get("src"), dict) else {}
        preview = _http_url(src.get("large") or src.get("medium") or src.get("original"))
        full = _http_url(src.get("original") or src.get("large") or src.get("medium"))
        if not preview or not full:
            continue
        results.append(
            {
                "id": f"pexels-{photo.get('id')}",
                "provider": "pexels",
                "media_type": "image",
                "title": _short(photo.get("alt") or "Pexels", 200),
                "preview_url": preview,
                "url": full,
                "page_url": _http_url(photo.get("url")) or None,
                "author": _short(photo.get("photographer"), 120) or None,
                "license": "Pexels License",
                "width": _to_int(photo.get("width")),
                "height": _to_int(photo.get("height")),
            }
        )
    return results


def _search_pexels_videos(query: str, count: int, timeout: float) -> List[Dict[str, Any]]:
    api_key = (settings.PEXELS_API_KEY or "").strip()
    if not api_key:
        return []
    response = requests.get(
        "https://api.pexels.com/videos/search",
        params={"query": query, "per_page": min(count, 20), "page": 1},
        headers={"Authorization": api_key, "User-Agent": USER_AGENT},
        timeout=timeout,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Pexels vídeos respondeu {response.status_code}")
    payload = response.json()
    results: List[Dict[str, Any]] = []
    for video in payload.get("videos", [])[:count]:
        files = video.get("video_files") if isinstance(video.get("video_files"), list) else []
        mp4 = [
            f
            for f in files
            if isinstance(f, dict)
            and str(f.get("file_type") or "").startswith("video/mp4")
            and _http_url(f.get("link"))
        ]
        if not mp4:
            continue
        mp4.sort(key=lambda f: (abs(int(f.get("width") or 0) - 1280), int(f.get("width") or 0)))
        preview = _http_url(video.get("image"))
        if not preview:
            continue
        user = video.get("user") if isinstance(video.get("user"), dict) else {}
        results.append(
            {
                "id": f"pexels-video-{video.get('id')}",
                "provider": "pexels",
                "media_type": "video",
                "title": _short(
                    video.get("url") and f"Vídeo Pexels #{video.get('id')}" or "Vídeo Pexels",
                    200,
                ),
                "preview_url": preview,
                "url": _http_url(mp4[0].get("link")),
                "page_url": _http_url(video.get("url")) or None,
                "author": _short(user.get("name"), 120) or None,
                "license": "Pexels License",
                "width": _to_int(video.get("width")),
                "height": _to_int(video.get("height")),
                "duration": _to_int(video.get("duration")),
            }
        )
    return results


def _search_pixabay_images(query: str, count: int, timeout: float) -> List[Dict[str, Any]]:
    api_key = (settings.PIXABAY_API_KEY or "").strip()
    if not api_key:
        return []
    response = requests.get(
        "https://pixabay.com/api/",
        params={
            "key": api_key,
            "q": query,
            "image_type": "photo",
            "per_page": max(3, min(count, 20)),
            "safesearch": "true",
        },
        headers={"User-Agent": USER_AGENT},
        timeout=timeout,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Pixabay respondeu {response.status_code}")
    payload = response.json()
    results: List[Dict[str, Any]] = []
    for hit in payload.get("hits", [])[:count]:
        preview = _http_url(hit.get("webformatURL") or hit.get("previewURL"))
        full = _http_url(hit.get("largeImageURL") or hit.get("webformatURL"))
        if not preview or not full:
            continue
        results.append(
            {
                "id": f"pixabay-{hit.get('id')}",
                "provider": "pixabay",
                "media_type": "image",
                "title": _short(hit.get("tags") or "Pixabay", 200),
                "preview_url": preview,
                "url": full,
                "page_url": _http_url(hit.get("pageURL")) or None,
                "author": _short(hit.get("user"), 120) or None,
                "license": "Pixabay License",
                "width": _to_int(hit.get("imageWidth")),
                "height": _to_int(hit.get("imageHeight")),
            }
        )
    return results


def _search_openverse(query: str, count: int, timeout: float) -> List[Dict[str, Any]]:
    response = requests.get(
        "https://api.openverse.org/v1/images/",
        params={
            "q": query,
            "page_size": max(1, min(count, 20)),
            "mature": "false",
            "license_type": "commercial",
        },
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=timeout,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Openverse respondeu {response.status_code}")
    payload = response.json()
    results: List[Dict[str, Any]] = []
    for item in payload.get("results", [])[:count]:
        full = _http_url(item.get("url"))
        preview = _http_url(item.get("thumbnail")) or full
        if not preview or not full:
            continue
        license_name = str(item.get("license") or "").strip()
        version = str(item.get("license_version") or "").strip()
        if license_name:
            license_name = f"CC {license_name.upper()}{(' ' + version) if version else ''}"
        results.append(
            {
                "id": f"openverse-{item.get('id')}",
                "provider": "openverse",
                "media_type": "image",
                "title": _short(item.get("title") or "Openverse", 200),
                "preview_url": preview,
                "url": full,
                "page_url": _http_url(item.get("foreign_landing_url")) or None,
                "author": _short(item.get("creator"), 120) or None,
                "license": license_name or None,
                "width": _to_int(item.get("width")),
                "height": _to_int(item.get("height")),
            }
        )
    return results


def _search_wikimedia(query: str, count: int, timeout: float) -> List[Dict[str, Any]]:
    response = requests.get(
        "https://commons.wikimedia.org/w/api.php",
        params={
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {query}",
            "gsrnamespace": 6,
            "gsrlimit": max(1, min(count, 20)),
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|mime|size",
            "iiurlwidth": 640,
        },
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=timeout,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Wikimedia respondeu {response.status_code}")
    payload = response.json()
    pages = (payload.get("query") or {}).get("pages") or {}
    results: List[Dict[str, Any]] = []
    for page in pages.values():
        if not isinstance(page, dict):
            continue
        info_list = page.get("imageinfo")
        if not isinstance(info_list, list) or not info_list:
            continue
        info = info_list[0] if isinstance(info_list[0], dict) else {}
        mime = str(info.get("mime") or "")
        if not mime.startswith("image/"):
            continue
        full = _http_url(info.get("url"))
        preview = _http_url(info.get("thumburl")) or full
        if not preview or not full:
            continue
        meta = info.get("extmetadata") if isinstance(info.get("extmetadata"), dict) else {}
        license_name = _short((meta.get("LicenseShortName") or {}).get("value"), 80)
        artist = _clean_artist((meta.get("Artist") or {}).get("value"))
        title = str(page.get("title") or "Wikimedia Commons")
        if title.startswith("File:"):
            title = title[len("File:") :]
        results.append(
            {
                "id": f"wikimedia-{page.get('pageid')}",
                "provider": "wikimedia",
                "media_type": "image",
                "title": _short(title.rsplit(".", 1)[0], 200),
                "preview_url": preview,
                "url": full,
                "page_url": _http_url(info.get("descriptionurl")) or None,
                "author": artist or None,
                "license": license_name or None,
                "width": _to_int(info.get("width")),
                "height": _to_int(info.get("height")),
            }
        )
    return results


# ---------------------------------------------------------------------------
# Orquestração + cache
# ---------------------------------------------------------------------------
def _run_provider(
    name: str, fn: Callable[[str, int, float], List[Dict[str, Any]]], query: str, count: int, timeout: float
) -> List[Dict[str, Any]]:
    try:
        return fn(query, count, timeout)
    except Exception as exc:  # um provedor indisponível não deve falhar a busca
        logger.warning("Provedor de materiais %s falhou: %s", name, exc)
        return []


def _cached(key: Tuple[str, str, int]) -> Optional[Dict[str, Any]]:
    now = time.time()
    with _CACHE_LOCK:
        entry = _CACHE.get(key)
        if entry and now < entry[0]:
            return entry[1]
        if entry:
            _CACHE.pop(key, None)
    return None


def _store(key: Tuple[str, str, int], value: Dict[str, Any]) -> None:
    with _CACHE_LOCK:
        if len(_CACHE) >= CACHE_MAX_ENTRIES:
            for stale_key in list(_CACHE)[: CACHE_MAX_ENTRIES // 2]:
                _CACHE.pop(stale_key, None)
        _CACHE[key] = (time.time() + CACHE_TTL_SECONDS, value)


def search_media(query: str, *, media_type: str = "image", count: int = 8) -> Dict[str, Any]:
    """Pesquisa recursos visuais gratuitos para acompanhar um vídeo."""
    cleaned_query = _short(query, 120)
    media_type = "video" if media_type == "video" else "image"
    count = max(1, min(int(count), 12))
    timeout = settings.MEDIA_TIMEOUT_SECONDS
    pexels_enabled = bool((settings.PEXELS_API_KEY or "").strip())

    if not cleaned_query:
        return {
            "query": "",
            "media_type": media_type,
            "results": [],
            "sources": [],
            "video_available": pexels_enabled,
            "notice": "Indique um tema para buscar recursos visuais.",
        }

    cache_key = (cleaned_query.lower(), media_type, count)
    cached = _cached(cache_key)
    if cached is not None:
        return cached

    if media_type == "video":
        providers: List[Tuple[str, Callable[..., List[Dict[str, Any]]]]] = [
            ("pexels", _search_pexels_videos)
        ]
    else:
        providers = [
            ("openverse", _search_openverse),
            ("wikimedia", _search_wikimedia),
        ]
        if (settings.PIXABAY_API_KEY or "").strip():
            providers.insert(0, ("pixabay", _search_pixabay_images))
        if pexels_enabled:
            providers.insert(0, ("pexels", _search_pexels_images))

    with ThreadPoolExecutor(max_workers=len(providers)) as pool:
        futures = [
            (name, pool.submit(_run_provider, name, fn, cleaned_query, count, timeout))
            for name, fn in providers
        ]
        per_provider = [(name, future.result()) for name, future in futures]

    results: List[Dict[str, Any]] = []
    sources: List[str] = []
    seen_urls = set()
    for name, items in per_provider:
        if not items:
            continue
        used = False
        for item in items:
            url = item.get("url")
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            results.append(item)
            used = True
            if len(results) >= count:
                break
        if used:
            sources.append(name)
        if len(results) >= count:
            break

    notice: Optional[str] = None
    if not results:
        if media_type == "video":
            notice = (
                "Não há vídeos de stock disponíveis para este tema neste momento. "
                "Experimente buscar imagens."
            )
        else:
            notice = "Não foram encontradas imagens para este tema. Tente outras palavras."

    response = {
        "query": cleaned_query,
        "media_type": media_type,
        "results": results,
        "sources": sources,
        "video_available": pexels_enabled,
        "notice": notice,
    }
    _store(cache_key, response)
    return response
