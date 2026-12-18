# -*- coding: utf-8 -*-
"""
Publica en Instagram (feed) usando Instagram Graph API.
La imagen se publica antes en GitHub Pages (src/github_pages.py) para tener una URL publica.
"""
import time
from pathlib import Path
from typing import Tuple

import requests

from config import INSTAGRAM_BUSINESS_ID, LINK_BIO, META_GRAPH_VERSION
from src.github_pages import publicar_imagen
from src.meta_token import asegurar_token

GRAPH = f"https://graph.facebook.com/{META_GRAPH_VERSION}"


def _error(d: dict, por_defecto: str) -> str:
    e = d.get("error") or {}
    msg = e.get("error_user_msg") or e.get("message") or por_defecto
    code = e.get("code")
    return f"{msg} (code {code})" if code else msg


def _esperar_contenedor(creation_id: str, token: str, intentos: int = 10) -> Tuple[bool, str]:
    for _ in range(intentos):
        r = requests.get(
            f"{GRAPH}/{creation_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=20,
        )
        d = r.json()
        estado = d.get("status_code")
        if estado == "FINISHED":
            return True, ""
        if estado in ("ERROR", "EXPIRED"):
            return False, f"Instagram no pudo procesar la imagen: {d.get('status', estado)}"
        if "error" in d:
            return False, _error(d, "Error consultando el contenedor")
        time.sleep(3)
    return False, "Instagram tardo demasiado en procesar la imagen"


def publicar_instagram(copy_instagram: str, ruta_imagen: Path) -> Tuple[bool, str]:
    """
    Flujo IG:
    1) Publicar la imagen en GitHub Pages (URL publica, JPEG)
    2) POST /{ig_user_id}/media  -> contenedor
    3) Esperar a que el contenedor este FINISHED
    4) POST /{ig_user_id}/media_publish
    """
    if not INSTAGRAM_BUSINESS_ID:
        return False, "Falta INSTAGRAM_BUSINESS_ID en .env"
    token, aviso = asegurar_token()
    if not token:
        return False, aviso

    ok, image_url = publicar_imagen(ruta_imagen)
    if not ok:
        return False, f"No se pudo publicar la imagen en GitHub Pages: {image_url}"

    caption = f"{copy_instagram}\n\n{LINK_BIO}".strip()
    try:
        create_r = requests.post(
            f"{GRAPH}/{INSTAGRAM_BUSINESS_ID}/media",
            data={"image_url": image_url, "caption": caption, "access_token": token},
            timeout=30,
        )
        create_data = create_r.json()
        creation_id = create_data.get("id")
        if not creation_id:
            return False, _error(create_data, "Error creando contenedor IG")

        ok, err = _esperar_contenedor(creation_id, token)
        if not ok:
            return False, err

        publish_r = requests.post(
            f"{GRAPH}/{INSTAGRAM_BUSINESS_ID}/media_publish",
            data={"creation_id": creation_id, "access_token": token},
            timeout=30,
        )
        publish_data = publish_r.json()
        if publish_data.get("id"):
            extra = f" {aviso}" if aviso else ""
            return True, f"Publicado en Instagram. Media ID: {publish_data['id']}.{extra}"
        return False, _error(publish_data, "Error publicando en Instagram")
    except (requests.RequestException, ValueError) as e:
        return False, f"Excepcion Instagram: {e}"
