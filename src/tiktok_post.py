# -*- coding: utf-8 -*-
"""
Publica en TikTok usando Content Posting API (foto, PULL_FROM_URL).
La imagen se publica antes en GitHub Pages, cuyo prefijo
https://mrchorusman.github.io/Auto-AAH-RRSS/ esta verificado en el portal de TikTok.
TikTok solo acepta JPEG o WEBP, <= 1080p (src/github_pages.py ya la convierte).
"""
import time
from pathlib import Path
from typing import Tuple

import requests

from config import TIKTOK_ACCESS_TOKEN
from src.github_pages import publicar_imagen

API = "https://open.tiktokapis.com/v2/post/publish"


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {TIKTOK_ACCESS_TOKEN}",
        "Content-Type": "application/json; charset=UTF-8",
    }


def _ok(r: requests.Response, d: dict) -> bool:
    return r.status_code == 200 and d.get("error", {}).get("code") in ("ok", None)


def _error(d: dict, por_defecto: str) -> str:
    e = d.get("error") or {}
    code = e.get("code")
    msg = e.get("message") or por_defecto
    return f"{msg} ({code})" if code and code != "ok" else msg


def _query_creator_info() -> Tuple[bool, dict]:
    try:
        r = requests.post(f"{API}/creator_info/query/", headers=_headers(), json={}, timeout=20)
        d = r.json()
        return _ok(r, d), d
    except (requests.RequestException, ValueError) as e:
        return False, {"error": {"message": str(e)}}


def _consultar_estado(publish_id: str, intentos: int = 12, pausa: int = 5) -> Tuple[str, str]:
    """Devuelve (status, fail_reason). Para en cuanto TikTok da un estado final."""
    estado, motivo = "PROCESSING_DOWNLOAD", ""
    for _ in range(intentos):
        time.sleep(pausa)
        try:
            r = requests.post(f"{API}/status/fetch/", headers=_headers(), json={"publish_id": publish_id}, timeout=20)
            d = r.json()
        except (requests.RequestException, ValueError):
            continue
        data = d.get("data") or {}
        estado = data.get("status", estado)
        motivo = data.get("fail_reason", "")
        if estado in ("PUBLISH_COMPLETE", "FAILED", "SEND_TO_USER_INBOX"):
            break
    return estado, motivo


def publicar_tiktok(copy_tiktok: str, ruta_imagen: Path) -> Tuple[bool, str]:
    """
    Publica una foto en TikTok.
    Mientras la app no pase la auditoria de TikTok, solo se puede publicar en privado (SELF_ONLY).
    """
    if not TIKTOK_ACCESS_TOKEN:
        return False, "Falta TIKTOK_ACCESS_TOKEN en .env"

    ok_info, info = _query_creator_info()
    if not ok_info:
        return False, f"TikTok rechazo la consulta del creador: {_error(info, 'error desconocido')}"
    levels = (info.get("data") or {}).get("privacy_level_options") or []
    if "PUBLIC_TO_EVERYONE" in levels:
        privacy = "PUBLIC_TO_EVERYONE"
    elif levels:
        privacy = levels[0]
    else:
        privacy = "SELF_ONLY"

    ok, image_url = publicar_imagen(ruta_imagen)
    if not ok:
        return False, f"No se pudo publicar la imagen en GitHub Pages: {image_url}"

    texto = (copy_tiktok or "").strip()
    title = texto if len(texto) <= 90 else texto[:87] + "..."

    payload = {
        "post_info": {
            "title": title,
            "description": texto[:4000],
            "privacy_level": privacy,
            "disable_comment": False,
            "auto_add_music": True,
            "brand_content_toggle": False,
            "brand_organic_toggle": False,
        },
        "source_info": {
            "source": "PULL_FROM_URL",
            "photo_images": [image_url],
            "photo_cover_index": 0,
        },
        "post_mode": "DIRECT_POST",
        "media_type": "PHOTO",
    }

    try:
        r = requests.post(f"{API}/content/init/", headers=_headers(), json=payload, timeout=30)
        d = r.json()
    except (requests.RequestException, ValueError) as e:
        return False, f"Excepcion TikTok: {e}"
    if not _ok(r, d):
        err = _error(d, "Error en TikTok publish init")
        if "url_ownership_unverified" in err:
            err += f". Verifica el prefijo de {image_url.rsplit('/', 2)[0]}/ en TikTok Developers > URL properties"
        return False, err

    publish_id = (d.get("data") or {}).get("publish_id", "")
    estado, motivo = _consultar_estado(publish_id) if publish_id else ("", "")
    if estado == "FAILED":
        return False, f"TikTok no pudo publicar: {motivo or 'sin motivo'} (publish_id={publish_id})"
    visibilidad = "" if privacy == "PUBLIC_TO_EVERYONE" else f" Visibilidad: {privacy} (app sin auditar)."
    if estado == "PUBLISH_COMPLETE":
        return True, f"Publicado en TikTok.{visibilidad}"
    return True, f"Publicacion TikTok en curso ({estado or 'sin estado'}), publish_id={publish_id}.{visibilidad}"
