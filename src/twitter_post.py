# -*- coding: utf-8 -*-
"""
Publica en X (Twitter) usando la API.
Devuelve (ok, mensaje) para que el bot muestre el motivo real de un fallo.
"""
from pathlib import Path
from typing import Optional, Tuple

import requests
import tweepy
from requests_oauthlib import OAuth1

from config import (
    TWITTER_ACCESS_TOKEN,
    TWITTER_ACCESS_TOKEN_SECRET,
    TWITTER_API_KEY,
    TWITTER_API_SECRET,
)

MEDIA_V2 = "https://api.x.com/2/media/upload"


def _describir(e: Exception) -> str:
    if isinstance(e, tweepy.HTTPException):
        status = e.response.status_code if e.response is not None else "?"
        detalle = "; ".join(e.api_messages) or str(e)
        pista = {
            401: " Revisa las claves TWITTER_* (credenciales no validas).",
            403: " La app no tiene permiso de escritura o el plan de la API no lo permite.",
            429: " Limite de la API alcanzado; prueba mas tarde.",
        }.get(status, "")
        return f"HTTP {status}: {detalle.rstrip('.')}.{pista}"
    return f"{type(e).__name__}: {e}"


def _subir_media(ruta: Path) -> str:
    """Sube la imagen. Prueba la API v2 y, si falla, la v1.1. Devuelve media_id o lanza excepcion."""
    auth = OAuth1(TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_TOKEN_SECRET)
    error_v2 = ""
    try:
        with open(ruta, "rb") as f:
            r = requests.post(
                MEDIA_V2,
                auth=auth,
                files={"media": (ruta.name, f)},
                data={"media_category": "tweet_image"},
                timeout=60,
            )
        if r.ok:
            media_id = (r.json().get("data") or {}).get("id")
            if media_id:
                return str(media_id)
        error_v2 = f"v2 HTTP {r.status_code}: {r.text[:200]}"
    except (requests.RequestException, ValueError) as e:
        error_v2 = f"v2 {e}"
    try:
        api_v1 = tweepy.API(
            tweepy.OAuth1UserHandler(
                TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_TOKEN_SECRET
            )
        )
        return str(api_v1.media_upload(filename=str(ruta)).media_id)
    except Exception as e:
        raise RuntimeError(f"No se pudo subir la imagen a X ({error_v2}; v1.1 {_describir(e)})") from e


def publicar_x(texto: str, ruta_imagen: Optional[Path] = None) -> Tuple[bool, str]:
    if not all([TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_TOKEN_SECRET]):
        return False, "Faltan claves TWITTER_* en .env"
    if ruta_imagen and not Path(ruta_imagen).exists():
        return False, f"No existe la imagen del borrador: {ruta_imagen}"
    try:
        client = tweepy.Client(
            consumer_key=TWITTER_API_KEY,
            consumer_secret=TWITTER_API_SECRET,
            access_token=TWITTER_ACCESS_TOKEN,
            access_token_secret=TWITTER_ACCESS_TOKEN_SECRET,
        )
        if ruta_imagen:
            media_id = _subir_media(Path(ruta_imagen))
            resp = client.create_tweet(text=texto[:280], media_ids=[media_id])
        else:
            resp = client.create_tweet(text=texto[:280])
        tweet_id = (resp.data or {}).get("id", "")
        return True, f"Publicado en X. https://x.com/i/status/{tweet_id}" if tweet_id else "Publicado en X."
    except Exception as e:
        msg = _describir(e)
        print(f"[X] Error publicando: {msg}")
        return False, msg
